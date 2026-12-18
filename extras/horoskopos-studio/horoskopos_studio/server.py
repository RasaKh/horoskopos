# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Local HTTP server for horoskopos-studio interactive exploration."""

from __future__ import annotations

import json
import math
import threading
import webbrowser
from dataclasses import dataclass, field
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from horoskopos import HOUSE_SYSTEMS, PolarHousesError, Settings, Subject
from horoskopos_core.apparent import PERSPECTIVES, POSITION_MODES
from horoskopos_core.ayanamsa import AYANAMSA_NAMES

from .data import chart_payload, transit_snapshot
from .html import render_html
from .svg import render_biwheel_svg, render_natal_svg, render_vedic_svg
from .themes import THEMES

_MAX_BODY_BYTES = 64 * 1024  # 64 KB cap on JSON POST payloads

_PRESET_CITIES: list[dict[str, Any]] = [
    {"name": "Istanbul", "lat": 41.0082, "lon": 28.9784, "tz": "Europe/Istanbul"},
    {"name": "London", "lat": 51.5074, "lon": -0.1278, "tz": "Europe/London"},
    {"name": "New York", "lat": 40.7128, "lon": -74.0060, "tz": "America/New_York"},
    {"name": "Tokyo", "lat": 35.6762, "lon": 139.6503, "tz": "Asia/Tokyo"},
    {"name": "Mumbai", "lat": 19.0760, "lon": 72.8777, "tz": "Asia/Kolkata"},
    {"name": "Tromsø Polar", "lat": 69.6492, "lon": 18.9553, "tz": "Europe/Oslo"},
]


def _default_subject() -> Subject:
    return Subject(
        1990,
        7,
        15,
        10,
        30,
        0.0,
        lat=41.0082,
        lon=28.9784,
        tz="Europe/Istanbul",
        name="Istanbul Sample",
    )


def _parse_date_time(date_str: str, time_str: str) -> tuple[int, int, int, int, int, float]:
    date_parts = date_str.strip().split("-")
    if len(date_parts) != 3:
        raise ValueError(f"Invalid date {date_str!r}; expected YYYY-MM-DD")
    year, month, day = (int(p) for p in date_parts)

    time_parts = time_str.strip().split(":")
    if len(time_parts) not in (2, 3):
        raise ValueError(f"Invalid time {time_str!r}; expected HH:MM or HH:MM:SS")
    hour = int(time_parts[0])
    minute = int(time_parts[1])
    second = float(time_parts[2]) if len(time_parts) == 3 else 0.0
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0.0 <= second < 60.0):
        raise ValueError(f"Time out of range: {time_str!r}")
    return year, month, day, hour, minute, second


def _subject_from_params(params: dict[str, Any]) -> Subject:
    date_str = str(params.get("date", "")).strip()
    time_str = str(params.get("time", "12:00:00")).strip() or "12:00:00"
    if not date_str:
        raise ValueError("Missing required field 'date' (YYYY-MM-DD)")
    year, month, day, hour, minute, second = _parse_date_time(date_str, time_str)

    if "lat" not in params or "lon" not in params:
        raise ValueError("Missing required fields 'lat' and 'lon'")
    lat = float(params["lat"])
    lon = float(params["lon"])
    if not (-90.0 <= lat <= 90.0):
        raise ValueError(f"Latitude out of range [-90, 90]: {lat}")
    if not (-180.0 <= lon <= 360.0):
        raise ValueError(f"Longitude out of range [-180, 360]: {lon}")

    tz_name = str(params.get("tz", "UTC")).strip() or "UTC"
    try:
        ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
        raise ValueError(f"Invalid timezone {tz_name!r}") from exc

    name = str(params.get("name", "Chart")).strip() or "Chart"
    house_system = str(params.get("house_system", "P")).strip() or "P"
    if house_system not in HOUSE_SYSTEMS and not house_system.endswith(" on first"):
        raise ValueError(f"Unknown house_system {house_system!r}")

    polar_raw = params.get("polar_fallback")
    polar_fallback = str(polar_raw).strip() if polar_raw not in (None, "") else None
    if polar_fallback is not None and polar_fallback not in HOUSE_SYSTEMS:
        raise ValueError(f"Unknown polar_fallback {polar_fallback!r}")

    zodiac = str(params.get("zodiac", "tropical")).strip().lower()
    if zodiac not in ("tropical", "sidereal"):
        raise ValueError(f"Unknown zodiac {zodiac!r}; expected 'tropical' or 'sidereal'")

    ayanamsa = str(params.get("ayanamsa", "LAHIRI")).strip() or "LAHIRI"
    if ayanamsa not in AYANAMSA_NAMES:
        raise ValueError(f"Unknown ayanamsa {ayanamsa!r}")

    perspective = str(params.get("perspective", "geocentric")).strip().lower()
    if perspective not in PERSPECTIVES:
        raise ValueError(f"Unknown perspective {perspective!r}")

    position = str(params.get("position", "apparent")).strip().lower()
    if position not in POSITION_MODES:
        raise ValueError(f"Unknown position mode {position!r}")

    node = str(params.get("node", "true")).strip().lower()
    if node not in ("true", "mean"):
        raise ValueError(f"Unknown node mode {node!r}")

    lilith = str(params.get("lilith", "mean")).strip().lower()
    if lilith not in ("mean", "true", "interpolated"):
        raise ValueError(f"Unknown lilith mode {lilith!r}")

    altitude_m = float(params.get("altitude_m", 0.0))
    if not math.isfinite(altitude_m):
        raise ValueError(f"altitude_m must be finite, got {altitude_m!r}")
    settings = Settings(
        house_system=house_system,
        zodiac=zodiac,
        ayanamsa=ayanamsa,
        perspective=perspective,
        position=position,
        node=node,
        lilith=lilith,
        altitude_m=altitude_m,
        polar_fallback=polar_fallback,
    )
    return Subject(
        year,
        month,
        day,
        hour,
        minute,
        second,
        lat=lat,
        lon=lon,
        tz=tz_name,
        name=name,
        settings=settings,
    )


def _parse_iso_dt(value: Any, default_tz: Any) -> datetime:
    if value in (None, ""):
        return datetime.now(default_tz)
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=default_tz)
    return dt


def _options_payload() -> dict[str, Any]:
    return {
        "house_systems": dict(HOUSE_SYSTEMS),
        "ayanamsas": list(AYANAMSA_NAMES),
        "zodiacs": ["tropical", "sidereal"],
        "perspectives": list(PERSPECTIVES),
        "position_modes": list(POSITION_MODES),
        "node_modes": ["true", "mean"],
        "lilith_modes": ["mean", "true", "interpolated"],
        "themes": list(THEMES.keys()),
        "presets": _PRESET_CITIES,
    }


@dataclass
class _StudioState:
    subject: Subject
    theme: str = "astrolabe"
    lock: threading.Lock = field(default_factory=threading.Lock)


class StudioHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server carrying the active studio state."""

    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        state: _StudioState,
    ) -> None:
        self.studio_state = state
        super().__init__(server_address, _StudioHandler)


class _StudioHandler(BaseHTTPRequestHandler):
    server: StudioHTTPServer
    timeout = 15

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_bytes(
        self,
        status: int,
        content_type: str,
        body: bytes,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: Any) -> None:
        try:
            encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except ValueError as exc:
            status = HTTPStatus.INTERNAL_SERVER_ERROR
            encoded = json.dumps({"error": f"JSON serialization failed: {exc}"}).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", encoded)

    def _read_json_body(self) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            raise ValueError("Missing Content-Length header")
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError(f"Invalid Content-Length: {raw_len!r}") from exc
        if length < 0:
            raise ValueError("Negative Content-Length")
        if length > _MAX_BODY_BYTES:
            raise ValueError(f"Request body exceeds {_MAX_BODY_BYTES} bytes limit")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid JSON body: {exc}") from exc
        if not isinstance(parsed, dict):
            raise ValueError("JSON request body must be an object")
        return parsed

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/":
            state = self.server.studio_state
            with state.lock:
                subj = state.subject
                theme = state.theme
            try:
                html_doc = render_html(subj, theme=theme, server_mode=True)
            except (PolarHousesError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html_doc.encode("utf-8"))
            return

        if path == "/api/options":
            self._send_json(HTTPStatus.OK, _options_payload())
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        state = self.server.studio_state

        if path == "/api/chart":
            try:
                subj = _subject_from_params(body)
                tz_obj = subj.local.tzinfo or timezone.utc
                t_dt = _parse_iso_dt(body.get("transit_iso"), tz_obj)
                payload = chart_payload(
                    subj,
                    transit_dt=t_dt,
                    include_vedic=True,
                    include_keyframes=False,
                    include_stars=True,
                )
            except (PolarHousesError, ValueError, KeyError, TypeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            with state.lock:
                state.subject = subj
            self._send_json(HTTPStatus.OK, payload)
            return

        if path == "/api/transit":
            try:
                if isinstance(body.get("subject"), dict):
                    subj = _subject_from_params(body["subject"])
                else:
                    with state.lock:
                        subj = state.subject
                tz_obj = subj.local.tzinfo or timezone.utc
                iso_val = body.get("transit_iso", body.get("when", body.get("iso")))
                t_dt = _parse_iso_dt(iso_val, tz_obj)
                include_outer = bool(body.get("include_outer", True))
                snap = transit_snapshot(subj, t_dt, include_outer=include_outer)
            except (PolarHousesError, ValueError, KeyError, TypeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.OK, snap)
            return

        if path == "/api/svg":
            try:
                if isinstance(body.get("subject"), dict):
                    subj = _subject_from_params(body["subject"])
                else:
                    with state.lock:
                        subj = state.subject
                view = str(body.get("view", "natal")).strip()
                theme = str(body.get("theme", state.theme)).strip()
                divisional = str(body.get("divisional", "d1")).strip()
                aspect_mode = str(body.get("aspect_mode", "degree")).strip()
                show_outer = bool(body.get("show_outer", True))
                show_lots = bool(body.get("show_lots", True))
                tz_obj = subj.local.tzinfo or timezone.utc
                t_dt = _parse_iso_dt(body.get("transit_iso"), tz_obj)

                if view == "natal":
                    svg_out = render_natal_svg(
                        subj,
                        theme=theme,
                        aspect_mode=aspect_mode,
                        show_lots=show_lots,
                        show_outer=show_outer,
                    )
                elif view == "biwheel":
                    svg_out = render_biwheel_svg(
                        subj,
                        transit_dt=t_dt,
                        theme=theme,
                        show_outer=show_outer,
                    )
                elif view == "vedic_north":
                    svg_out = render_vedic_svg(
                        subj,
                        style="north",
                        divisional=divisional,
                        theme=theme,
                    )
                elif view == "vedic_south":
                    svg_out = render_vedic_svg(
                        subj,
                        style="south",
                        divisional=divisional,
                        theme=theme,
                    )
                else:
                    raise ValueError(
                        f"Unknown view {view!r}; expected one of "
                        "('natal', 'biwheel', 'vedic_north', 'vedic_south')"
                    )
            except (PolarHousesError, ValueError, KeyError, TypeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_bytes(
                HTTPStatus.OK,
                "image/svg+xml; charset=utf-8",
                svg_out.encode("utf-8"),
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    initial_subject: Subject | None = None,
    theme: str = "astrolabe",
) -> StudioHTTPServer:
    """Create and bind a ``StudioHTTPServer`` instance without starting its loop."""
    if theme not in THEMES:
        raise ValueError(f"Unknown theme {theme!r}; expected one of {tuple(THEMES)}")
    subj = initial_subject if initial_subject is not None else _default_subject()
    state = _StudioState(subject=subj, theme=theme)
    return StudioHTTPServer((host, int(port)), state)


def serve_studio(
    initial_subject: Subject | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    theme: str = "astrolabe",
    open_browser: bool = True,
) -> None:
    """Start the local horoskopos-studio HTTP server until interrupted."""
    server = create_server(
        host=host,
        port=port,
        initial_subject=initial_subject,
        theme=theme,
    )
    bound_host, bound_port = server.server_address[:2]
    url = f"http://{bound_host}:{bound_port}/"
    print(f"horoskopos-studio serving at {url} (Ctrl+C to stop)")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


__all__ = ["StudioHTTPServer", "create_server", "serve_studio"]
