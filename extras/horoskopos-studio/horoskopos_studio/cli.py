# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Command-line interface for horoskopos-studio."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Sequence
from zoneinfo import ZoneInfo

from horoskopos import HOUSE_SYSTEMS, PolarHousesError, Settings, Subject
from horoskopos_core.apparent import PERSPECTIVES
from horoskopos_core.ayanamsa import AYANAMSA_NAMES

from .data import chart_payload
from .html import render_html
from .server import _parse_date_time, _parse_iso_dt, serve_studio
from .svg import render_biwheel_svg, render_natal_svg, render_synastry_svg, render_vedic_svg
from .themes import THEMES


def _add_common_chart_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--date", help="Local date YYYY-MM-DD (default: today in --tz)")
    parser.add_argument("--time", help="Local time HH:MM or HH:MM:SS (default: 12:00 if --date given, else now)")
    parser.add_argument("--lat", type=float, default=41.0082, help="Observer latitude (default: 41.0082)")
    parser.add_argument("--lon", type=float, default=28.9784, help="Observer longitude (default: 28.9784)")
    parser.add_argument("--tz", default="Europe/Istanbul", help="IANA timezone (default: Europe/Istanbul)")
    parser.add_argument("--name", default="Chart", help="Chart title/name")
    parser.add_argument(
        "--house",
        default="P",
        help=f"House system code (default: P; {len(HOUSE_SYSTEMS)} systems or '<Planet> on first')",
    )
    parser.add_argument(
        "--polar-fallback",
        default=None,
        choices=("O", "W", "A"),
        help="Fallback house system inside polar circles",
    )
    parser.add_argument("--zodiac", default="tropical", choices=("tropical", "sidereal"), help="Zodiac mode")
    parser.add_argument(
        "--ayanamsa",
        default="LAHIRI",
        choices=tuple(AYANAMSA_NAMES),
        help="Ayanamsa for sidereal zodiac (default: LAHIRI)",
    )
    parser.add_argument(
        "--perspective",
        default="geocentric",
        choices=tuple(PERSPECTIVES),
        help="Observer perspective (default: geocentric)",
    )
    parser.add_argument("--node", default="true", choices=("true", "mean"), help="Lunar node mode")
    parser.add_argument(
        "--lilith",
        default="mean",
        choices=("mean", "true", "interpolated"),
        help="Black Moon Lilith mode",
    )
    parser.add_argument(
        "--theme",
        default="astrolabe",
        choices=tuple(THEMES.keys()),
        help="Visual theme (default: astrolabe)",
    )


def _subject_from_args(args: argparse.Namespace) -> Subject:
    tz_obj = ZoneInfo(args.tz)
    now_local = datetime.now(tz_obj)
    if args.date:
        date_str = args.date
        time_str = args.time or "12:00:00"
    else:
        date_str = now_local.date().isoformat()
        time_str = args.time or now_local.strftime("%H:%M:%S")

    year, month, day, hour, minute, second = _parse_date_time(date_str, time_str)
    settings = Settings(
        house_system=args.house,
        zodiac=args.zodiac,
        ayanamsa=args.ayanamsa,
        perspective=args.perspective,
        node=args.node,
        lilith=args.lilith,
        polar_fallback=args.polar_fallback,
    )
    return Subject(
        year,
        month,
        day,
        hour,
        minute,
        second,
        lat=args.lat,
        lon=args.lon,
        tz=args.tz,
        name=args.name,
        settings=settings,
    )


def _write_output(text: str, output_path: str | None) -> None:
    if output_path and output_path != "-":
        Path(output_path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
        if not text.endswith("\n"):
            sys.stdout.write("\n")


def _partner_subject_from_args(args: argparse.Namespace, primary: Subject) -> Subject:
    if not args.date2:
        raise ValueError("--date2 is required when --view synastry is used")
    time_str = args.time2 or "12:00:00"
    year, month, day, hour, minute, second = _parse_date_time(args.date2, time_str)
    lat = primary.lat if args.lat2 is None else args.lat2
    lon = primary.lon if args.lon2 is None else args.lon2
    tz = primary.tz if args.tz2 is None else args.tz2
    return Subject(
        year,
        month,
        day,
        hour,
        minute,
        second,
        lat=lat,
        lon=lon,
        tz=tz,
        name=args.name2,
        settings=primary.settings,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level ``horoskopos-studio`` CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="horoskopos-studio",
        description="Standalone SVG/HTML chart studio and local server for horoskopos.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_svg = sub.add_parser("svg", help="Render a standalone SVG chart")
    _add_common_chart_args(p_svg)
    p_svg.add_argument(
        "--view",
        default="natal",
        choices=("natal", "biwheel", "synastry", "vedic-north", "vedic-south"),
        help="SVG chart view (default: natal)",
    )
    p_svg.add_argument("--date2", default=None, help="Partner local date YYYY-MM-DD (for synastry view)")
    p_svg.add_argument("--time2", default=None, help="Partner local time HH:MM or HH:MM:SS (default: 12:00)")
    p_svg.add_argument("--lat2", type=float, default=None, help="Partner latitude (default: --lat)")
    p_svg.add_argument("--lon2", type=float, default=None, help="Partner longitude (default: --lon)")
    p_svg.add_argument("--tz2", default=None, help="Partner IANA timezone (default: --tz)")
    p_svg.add_argument("--name2", default="Partner", help="Partner chart title/name (default: Partner)")
    p_svg.add_argument("--divisional", default="d1", choices=("d1", "d9"), help="Vedic divisional chart")
    p_svg.add_argument(
        "--aspect-mode",
        default="degree",
        choices=("degree", "modern", "sign"),
        help="Natal aspect mode (default: degree)",
    )
    p_svg.add_argument("--transit", default=None, help="Transit ISO datetime for biwheel view")
    p_svg.add_argument("--no-outer", action="store_true", help="Hide Uranus/Neptune/Pluto")
    p_svg.add_argument("--no-lots", action="store_true", help="Hide Hermetic lots ring")
    p_svg.add_argument("-o", "--output", default=None, help="Output file path (default: stdout)")

    p_html = sub.add_parser("html", help="Render a self-contained interactive HTML studio file")
    _add_common_chart_args(p_html)
    p_html.add_argument("--transit", default=None, help="Initial transit ISO datetime")
    p_html.add_argument("-o", "--output", default=None, help="Output file path (default: stdout)")

    p_serve = sub.add_parser("serve", help="Start the local interactive horoskopos-studio web server")
    _add_common_chart_args(p_serve)
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    p_serve.add_argument("--no-open", action="store_true", help="Do not open a browser window automatically")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint returning process exit status."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        subject = _subject_from_args(args)
        if args.command == "svg":
            show_outer = not args.no_outer
            show_lots = not args.no_lots
            if args.view == "natal":
                out = render_natal_svg(
                    subject,
                    theme=args.theme,
                    aspect_mode=args.aspect_mode,
                    show_lots=show_lots,
                    show_outer=show_outer,
                )
            elif args.view == "biwheel":
                t_dt = _parse_iso_dt(args.transit, subject.local.tzinfo) if args.transit else None
                out = render_biwheel_svg(
                    subject,
                    transit_dt=t_dt,
                    theme=args.theme,
                    show_outer=show_outer,
                )
            elif args.view == "synastry":
                partner = _partner_subject_from_args(args, subject)
                out = render_synastry_svg(
                    subject,
                    partner,
                    theme=args.theme,
                    show_outer=show_outer,
                )
            elif args.view == "vedic-north":
                out = render_vedic_svg(
                    subject,
                    style="north",
                    divisional=args.divisional,
                    theme=args.theme,
                )
            else:
                out = render_vedic_svg(
                    subject,
                    style="south",
                    divisional=args.divisional,
                    theme=args.theme,
                )
            _write_output(out, args.output)
            return 0

        if args.command == "html":
            t_dt = _parse_iso_dt(args.transit, subject.local.tzinfo) if args.transit else None
            payload = chart_payload(
                subject,
                transit_dt=t_dt,
                include_vedic=True,
                include_keyframes=True,
                include_stars=True,
            )
            out = render_html(payload, theme=args.theme, server_mode=False)
            _write_output(out, args.output)
            return 0

        if args.command == "serve":
            serve_studio(
                subject,
                host=args.host,
                port=args.port,
                theme=args.theme,
                open_browser=not args.no_open,
            )
            return 0
    except (PolarHousesError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return 0


__all__ = ["build_parser", "main"]
