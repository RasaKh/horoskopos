# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Standalone SVG chart renderers for horoskopos-studio (Natal, Biwheel, Vedic)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Sequence

from horoskopos import Subject
from horoskopos.traditional import OUTER

from .data import chart_payload
from .themes import (
    ASPECT_GLYPHS,
    LOT_GLYPHS,
    PLANET_GLYPHS,
    SIGN_ABBR,
    SIGN_ELEMENTS,
    SIGN_GLYPHS,
    SIGNS,
    THEMES,
    VEDIC_ABBR,
    xml_escape,
)

_OUTER_SET: frozenset[str] = frozenset(OUTER)

_CARDINAL_ANGLES: tuple[str, ...] = ("ASC", "DSC", "MC", "IC")

_ASPECT_MODE_KEYS: dict[str, str] = {
    "degree": "aspects_degree_moiety",
    "modern": "aspects_degree_modern",
    "sign": "aspects_sign",
}

_SOUTH_GRID_COORDS: dict[str, tuple[int, int]] = {
    "Pisces": (0, 0),
    "Aries": (1, 0),
    "Taurus": (2, 0),
    "Gemini": (3, 0),
    "Cancer": (3, 1),
    "Leo": (3, 2),
    "Virgo": (3, 3),
    "Libra": (2, 3),
    "Scorpio": (1, 3),
    "Sagittarius": (0, 3),
    "Capricorn": (0, 2),
    "Aquarius": (0, 1),
}

_LOT_SHORT: dict[str, str] = {
    "Fortune": "Fo",
    "Spirit": "Sp",
    "Eros": "Er",
    "Necessity": "Ne",
    "Courage": "Co",
    "Victory": "Vi",
    "Nemesis": "Nm",
}


def _get_theme(theme: str) -> dict[str, Any]:
    if theme not in THEMES:
        raise ValueError(f"Unknown theme {theme!r}; expected one of {tuple(THEMES)}")
    return THEMES[theme]


def _coerce_payload(
    payload_or_subject: Subject | dict[str, Any],
    *,
    transit_dt: datetime | str | None = None,
    include_vedic: bool = False,
) -> dict[str, Any]:
    if isinstance(payload_or_subject, Subject):
        dt_arg = transit_dt
        if isinstance(dt_arg, str):
            dt_arg = datetime.fromisoformat(dt_arg)
        return chart_payload(
            payload_or_subject,
            transit_dt=dt_arg,
            include_vedic=include_vedic,
            include_keyframes=False,
            include_stars=False,
        )
    if isinstance(payload_or_subject, dict):
        return payload_or_subject
    raise TypeError(
        f"Expected Subject or chart_payload dict, got {type(payload_or_subject).__name__}"
    )


def _angle_lon(angles: dict[str, Any], key: str, default: float | None = None) -> float | None:
    raw = angles.get(key)
    if isinstance(raw, dict):
        val = raw.get("lon")
        return float(val) if val is not None else default
    if isinstance(raw, (int, float)):
        return float(raw)
    return default


def _wheel_xy(
    lon: float,
    asc_lon: float,
    r: float,
    cx: float = 450.0,
    cy: float = 450.0,
) -> tuple[float, float]:
    """Convert ecliptic longitude to SVG (x, y) with ASC at 9 o'clock and CCW progression."""
    theta = math.radians(180.0 - (float(lon) - float(asc_lon)))
    return (cx + r * math.cos(theta), cy + r * math.sin(theta))


def _sector_path(
    lon1: float,
    lon2: float,
    asc_lon: float,
    r_inner: float,
    r_outer: float,
    cx: float = 450.0,
    cy: float = 450.0,
) -> str:
    """Build an SVG path for an annular zodiac sector from ``lon1`` to ``lon2`` (CCW)."""
    ox1, oy1 = _wheel_xy(lon1, asc_lon, r_outer, cx, cy)
    ox2, oy2 = _wheel_xy(lon2, asc_lon, r_outer, cx, cy)
    ix2, iy2 = _wheel_xy(lon2, asc_lon, r_inner, cx, cy)
    ix1, iy1 = _wheel_xy(lon1, asc_lon, r_inner, cx, cy)
    large_arc = 1 if ((lon2 - lon1) % 360.0) > 180.0 else 0
    return (
        f"M {ox1:.2f} {oy1:.2f} "
        f"A {r_outer:.2f} {r_outer:.2f} 0 {large_arc} 0 {ox2:.2f} {oy2:.2f} "
        f"L {ix2:.2f} {iy2:.2f} "
        f"A {r_inner:.2f} {r_inner:.2f} 0 {large_arc} 1 {ix1:.2f} {iy1:.2f} Z"
    )


def _pava_non_decreasing(vals: list[float]) -> list[float]:
    """O(n) Pool Adjacent Violators Algorithm for L2-optimal monotonic projection."""
    blocks: list[list[float]] = []
    for val in vals:
        blocks.append([val, 1.0])
        while len(blocks) >= 2:
            m1 = blocks[-2][0] / blocks[-2][1]
            m2 = blocks[-1][0] / blocks[-1][1]
            if m1 > m2:
                b2 = blocks.pop()
                blocks[-1][0] += b2[0]
                blocks[-1][1] += b2[1]
            else:
                break
    out: list[float] = []
    for total, count in blocks:
        mean = total / count
        out.extend([mean] * int(count))
    return out


def _spread_angles(
    items: Sequence[tuple[str, float]],
    min_sep_deg: float = 8.5,
) -> list[tuple[str, float]]:
    """Spread nearby longitudes on the 360-degree circle while keeping order and minimizing drift."""
    n = len(items)
    if n == 0:
        return []
    sorted_items = sorted(
        ((key, float(lon) % 360.0) for key, lon in items),
        key=lambda item: item[1],
    )
    if n == 1:
        return sorted_items

    eff_sep = min(float(min_sep_deg), 350.0 / n)
    raw = [lon for _, lon in sorted_items]
    _, max_idx = max((((raw[(i + 1) % n] - raw[i]) % 360.0, i) for i in range(n)))
    start = (max_idx + 1) % n

    rot_items = sorted_items[start:] + sorted_items[:start]
    rot_raw: list[float] = []
    for idx, (_, lon) in enumerate(rot_items):
        val = lon
        if idx > 0:
            while val < rot_raw[-1]:
                val += 360.0
        rot_raw.append(val)

    z = [rot_raw[i] - i * eff_sep for i in range(n)]
    u: list[float] = []
    for _ in range(60):
        z = _pava_non_decreasing(z)
        u = [z[i] + i * eff_sep for i in range(n)]
        wrap_gap = (u[0] + 360.0) - u[-1]
        if wrap_gap >= eff_sep - 1e-9:
            break
        shift = (eff_sep - wrap_gap) * 0.5
        z[0] += shift
        z[-1] -= shift

    placed_rot = [(rot_items[i][0], u[i] % 360.0) for i in range(n)]
    return placed_rot[n - start :] + placed_rot[: n - start]


def _format_deg_min(lon: float) -> str:
    deg_in_sign = float(lon) % 30.0
    total_min = min(int(round(deg_in_sign * 60.0)), 30 * 60 - 1)
    deg, minute = divmod(total_min, 60)
    return f"{deg:02d}°{minute:02d}'"


def _svg_open(view_w: int, view_h: int, width: int, height: int) -> list[str]:
    return [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="0 0 {int(view_w)} {int(view_h)}" '
            f'width="{int(width)}" height="{int(height)}" '
            f'font-family="\'DejaVu Sans\', \'Noto Sans\', \'Segoe UI\', system-ui, sans-serif">'
        ),
    ]


def _render_backdrop(t: dict[str, Any], *, size: int, is_wheel: bool) -> list[str]:
    lines: list[str] = []
    if t["name"] == "astrolabe":
        cx = size / 2.0
        lines.append(f'<rect width="{size}" height="{size}" fill="{t["canvas"]}"/>')
        if is_wheel:
            lines.append("<defs>")
            lines.append(
                f'<radialGradient id="astrolabe-plate" cx="50%" cy="50%" r="50%">'
                f'<stop offset="0%" stop-color="{t["wheel_bg"]}" stop-opacity="0.92"/>'
                f'<stop offset="72%" stop-color="{t["wheel_bg"]}" stop-opacity="0.55"/>'
                f'<stop offset="100%" stop-color="{t["canvas"]}" stop-opacity="1"/>'
                f"</radialGradient>"
            )
            lines.append("</defs>")
            lines.append(
                f'<circle cx="{cx:.1f}" cy="{cx:.1f}" r="442.0" '
                f'fill="url(#astrolabe-plate)"/>'
            )
            for r_dec, op in ((442.0, 0.28), (434.0, 0.38), (422.0, 0.24)):
                lines.append(
                    f'<circle cx="{cx:.1f}" cy="{cx:.1f}" r="{r_dec:.1f}" '
                    f'fill="none" stroke="{t["gold_hairline"]}" stroke-width="0.7" '
                    f'stroke-opacity="{op}"/>'
                )
        else:
            lines.append(
                f'<rect x="10" y="10" width="{size - 20}" height="{size - 20}" '
                f'fill="none" stroke="{t["border"]}" stroke-width="1.1" stroke-opacity="0.7"/>'
            )
            lines.append(
                f'<rect x="15" y="15" width="{size - 30}" height="{size - 30}" '
                f'fill="none" stroke="{t["gold_hairline"]}" stroke-width="0.75" stroke-opacity="0.45"/>'
            )
    else:
        lines.append(f'<rect width="{size}" height="{size}" fill="{t["canvas"]}"/>')
        lines.append(
            f'<rect x="10" y="10" width="{size - 20}" height="{size - 20}" '
            f'fill="none" stroke="{t["ink"]}" stroke-width="1.2" stroke-opacity="0.55"/>'
        )
        lines.append(
            f'<rect x="15" y="15" width="{size - 30}" height="{size - 30}" '
            f'fill="none" stroke="{t["gold_hairline"]}" stroke-width="0.8" stroke-opacity="0.75"/>'
        )
        if is_wheel:
            cx = size / 2.0
            lines.append(
                f'<circle cx="{cx:.1f}" cy="{cx:.1f}" r="442.0" fill="none" '
                f'stroke="{t["gold_hairline"]}" stroke-width="0.9" stroke-opacity="0.5"/>'
            )
    return lines


def _render_zodiac_ring(
    t: dict[str, Any],
    asc_lon: float,
    *,
    r_inner: float,
    r_outer: float,
    r_glyph: float,
    r_abbr: float,
) -> list[str]:
    lines: list[str] = []
    elem_opacity = "0.11" if t["mode"] == "dark" else "0.09"
    border_col = t["gold_hairline"] if t["mode"] == "dark" else t["ink"]

    lines.append(f'<g id="zodiac-ring">')
    lines.append(
        f'<circle cx="450" cy="450" r="{r_outer:.2f}" fill="{t["wheel_ring"]}" '
        f'stroke="{border_col}" stroke-width="1.4" stroke-opacity="0.85"/>'
    )
    if t["name"] == "manuscript":
        lines.append(
            f'<circle cx="450" cy="450" r="{r_outer + 3.5:.2f}" fill="none" '
            f'stroke="{t["ink"]}" stroke-width="0.9" stroke-opacity="0.65"/>'
        )

    for idx, sign in enumerate(SIGNS):
        lon1 = idx * 30.0
        lon2 = lon1 + 30.0
        elem_color = t["elements"][SIGN_ELEMENTS[sign]]
        path_d = _sector_path(lon1, lon2, asc_lon, r_inner, r_outer)
        lines.append(
            f'<path d="{path_d}" fill="{elem_color}" fill-opacity="{elem_opacity}" '
            f'stroke="{t["hairline"]}" stroke-width="0.8"/>'
        )
        x1, y1 = _wheel_xy(lon1, asc_lon, r_inner)
        x2, y2 = _wheel_xy(lon1, asc_lon, r_outer)
        lines.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{t["hairline"]}" stroke-width="1.1"/>'
        )

        mid_lon = lon1 + 15.0
        gx, gy = _wheel_xy(mid_lon, asc_lon, r_glyph)
        lines.append(
            f'<text x="{gx:.2f}" y="{gy:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="18" fill="{elem_color}">{SIGN_GLYPHS[sign]}</text>'
        )
        ax, ay = _wheel_xy(mid_lon, asc_lon, r_abbr)
        lines.append(
            f'<text x="{ax:.2f}" y="{ay:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="8.5" font-weight="600" letter-spacing="0.8" '
            f'fill="{t["muted"]}">{xml_escape(SIGN_ABBR[sign].upper())}</text>'
        )

    for deg in range(360):
        if deg % 30 == 0:
            continue
        if deg % 10 == 0:
            tick_len, width, op = 12.0, 1.2, 0.9
        elif deg % 5 == 0:
            tick_len, width, op = 8.0, 0.95, 0.75
        else:
            tick_len, width, op = 4.5, 0.6, 0.48
        tx1, ty1 = _wheel_xy(float(deg), asc_lon, r_inner)
        tx2, ty2 = _wheel_xy(float(deg), asc_lon, r_inner + tick_len)
        lines.append(
            f'<line x1="{tx1:.2f}" y1="{ty1:.2f}" x2="{tx2:.2f}" y2="{ty2:.2f}" '
            f'stroke="{t["degree_tick"]}" stroke-width="{width}" stroke-opacity="{op}"/>'
        )

    lines.append(
        f'<circle cx="450" cy="450" r="{r_inner:.2f}" fill="{t["wheel_bg"]}" '
        f'stroke="{border_col}" stroke-width="1.3" stroke-opacity="0.85"/>'
    )
    lines.append("</g>")
    return lines


def _house_midpoints(cusps: Sequence[float], is_reversed: bool) -> list[float]:
    n = len(cusps)
    mids: list[float] = []
    for idx in range(n):
        c1 = float(cusps[idx]) % 360.0
        c2 = float(cusps[(idx + 1) % n]) % 360.0
        if is_reversed:
            arc = (c1 - c2) % 360.0
            mid = (c1 - arc / 2.0) % 360.0
        else:
            arc = (c2 - c1) % 360.0
            mid = (c1 + arc / 2.0) % 360.0
        mids.append(mid)
    return mids


def _render_houses_and_angles(
    t: dict[str, Any],
    houses: dict[str, Any],
    angles: dict[str, Any],
    asc_lon: float,
    *,
    r_inner: float,
    r_num_ring_outer: float,
    r_cusp_outer: float,
    r_num: float,
    r_angle_tip: float,
    r_angle_label: float,
) -> list[str]:
    cusps = houses.get("cusps") or []
    is_reversed = bool(houses.get("reversed", False))
    is_gauquelin = bool(houses.get("is_gauquelin", False)) or len(cusps) == 36
    n = len(cusps)

    lines = ['<g id="houses-and-angles">']
    lines.append(
        f'<circle cx="450" cy="450" r="{r_num_ring_outer:.2f}" fill="none" '
        f'stroke="{t["hairline"]}" stroke-width="0.85" stroke-opacity="0.75"/>'
    )
    lines.append(
        f'<circle cx="450" cy="450" r="{r_inner:.2f}" fill="none" '
        f'stroke="{t["hairline"]}" stroke-width="1.1"/>'
    )

    if n > 0:
        mids = _house_midpoints(cusps, is_reversed)
        for idx, cusp_lon in enumerate(cusps):
            x1, y1 = _wheel_xy(cusp_lon, asc_lon, r_inner)
            x2, y2 = _wheel_xy(cusp_lon, asc_lon, r_cusp_outer)
            if is_gauquelin:
                is_cardinal_sector = idx % 9 == 0
                sw = "1.2" if is_cardinal_sector else "0.65"
                op = "0.85" if is_cardinal_sector else "0.55"
            else:
                is_cardinal_sector = idx in (0, 3, 6, 9)
                sw = "1.3" if is_cardinal_sector else "0.85"
                op = "0.85" if is_cardinal_sector else "0.65"
            lines.append(
                f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
                f'stroke="{t["cusp_line"]}" stroke-width="{sw}" stroke-opacity="{op}"/>'
            )

        font_sz = "8" if is_gauquelin else "10.5"
        for idx, mid_lon in enumerate(mids):
            nx, ny = _wheel_xy(mid_lon, asc_lon, r_num)
            lines.append(
                f'<text x="{nx:.2f}" y="{ny:.2f}" text-anchor="middle" '
                f'dominant-baseline="central" font-size="{font_sz}" font-weight="600" '
                f'fill="{t["muted"]}">{idx + 1}</text>'
            )

    for key in _CARDINAL_ANGLES:
        lon = _angle_lon(angles, key)
        if lon is None:
            continue
        x1, y1 = _wheel_xy(lon, asc_lon, r_inner)
        x2, y2 = _wheel_xy(lon, asc_lon, r_angle_tip)
        lines.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{t["angle_line"]}" stroke-width="1.9" stroke-opacity="0.92"/>'
        )
        # Arrowhead pointing outward at r_angle_tip
        theta = math.radians(180.0 - (lon - asc_lon))
        ux, uy = math.cos(theta), math.sin(theta)
        px, py = -uy, ux
        tip_x, tip_y = 450.0 + (r_angle_tip + 2.0) * ux, 450.0 + (r_angle_tip + 2.0) * uy
        b1_x, b1_y = 450.0 + (r_angle_tip - 7.0) * ux + 4.0 * px, 450.0 + (r_angle_tip - 7.0) * uy + 4.0 * py
        b2_x, b2_y = 450.0 + (r_angle_tip - 7.0) * ux - 4.0 * px, 450.0 + (r_angle_tip - 7.0) * uy - 4.0 * py
        lines.append(
            f'<polygon points="{tip_x:.2f},{tip_y:.2f} {b1_x:.2f},{b1_y:.2f} {b2_x:.2f},{b2_y:.2f}" '
            f'fill="{t["angle_line"]}"/>'
        )
        lx, ly = _wheel_xy(lon, asc_lon, r_angle_label)
        lines.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="10.5" font-weight="700" fill="{t["angle_line"]}">'
            f'{xml_escape(key)}</text>'
        )

    lines.append("</g>")
    return lines


def _render_planet_ring(
    t: dict[str, Any],
    positions: dict[str, dict[str, Any]],
    asc_lon: float,
    *,
    group_id: str,
    show_outer: bool,
    r_tick_edge: float,
    r_glyph: float,
    r_label: float,
    min_sep_deg: float,
    glyph_color: str,
    glyph_size: int = 16,
    label_size: int = 8.5,
    tick_inward: bool = True,
) -> list[str]:
    filtered: list[tuple[str, float]] = [
        (name, float(info["lon"]))
        for name, info in positions.items()
        if show_outer or name not in _OUTER_SET
    ]
    spread = _spread_angles(filtered, min_sep_deg=min_sep_deg)
    step = -6.0 if tick_inward else 6.0
    glyph_edge = r_glyph + (11.0 if tick_inward else -11.0)

    lines = [f'<g id="{xml_escape(group_id)}">']
    for name, placed_lon in spread:
        info = positions[name]
        raw_lon = float(info["lon"])
        retro = bool(info.get("retrograde", False))
        glyph = PLANET_GLYPHS.get(name, name[:2])
        deg_label = _format_deg_min(raw_lon)
        sign_name = str(info.get("sign", ""))
        dms = str(info.get("dms", deg_label))

        tx1, ty1 = _wheel_xy(raw_lon, asc_lon, r_tick_edge)
        tx2, ty2 = _wheel_xy(raw_lon, asc_lon, r_tick_edge + step)
        gx_edge, gy_edge = _wheel_xy(placed_lon, asc_lon, glyph_edge)
        lines.append(
            f'<polyline points="{tx1:.2f},{ty1:.2f} {tx2:.2f},{ty2:.2f} {gx_edge:.2f},{gy_edge:.2f}" '
            f'fill="none" stroke="{glyph_color}" stroke-width="0.75" stroke-opacity="0.55"/>'
        )

        gx, gy = _wheel_xy(placed_lon, asc_lon, r_glyph)
        title_txt = f"{name} {dms} {sign_name}" + (" (R)" if retro else "")
        lines.append("<g>")
        lines.append(f"<title>{xml_escape(title_txt)}</title>")
        lines.append(
            f'<text x="{gx:.2f}" y="{gy:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="{glyph_size}" fill="{glyph_color}">{xml_escape(glyph)}</text>'
        )
        if retro:
            lines.append(
                f'<text x="{gx + glyph_size * 0.56:.2f}" y="{gy - glyph_size * 0.28:.2f}" '
                f'text-anchor="start" dominant-baseline="central" font-size="8.5" '
                f'font-weight="700" fill="{t["retrograde"]}">℞</text>'
            )

        lx, ly = _wheel_xy(placed_lon, asc_lon, r_label)
        lines.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="{label_size}" fill="{t["muted"]}">{xml_escape(deg_label)}</text>'
        )
        lines.append("</g>")

    lines.append("</g>")
    return lines


def _render_lots_ring(
    t: dict[str, Any],
    lots: dict[str, dict[str, Any]],
    asc_lon: float,
    *,
    r_inner: float,
    r_lot: float,
) -> list[str]:
    if not lots:
        return []
    items = [(name, float(info["lon"])) for name, info in lots.items()]
    spread = _spread_angles(items, min_sep_deg=6.0)
    lines = ['<g id="hermetic-lots">']
    lines.append(
        f'<circle cx="450" cy="450" r="{r_inner:.2f}" fill="none" '
        f'stroke="{t["hairline"]}" stroke-width="0.75" stroke-dasharray="2 3" stroke-opacity="0.65"/>'
    )
    for name, placed_lon in spread:
        info = lots[name]
        raw_lon = float(info["lon"])
        glyph = LOT_GLYPHS.get(name, "◇")
        short = _LOT_SHORT.get(name, name[:2])
        tx1, ty1 = _wheel_xy(raw_lon, asc_lon, r_inner)
        tx2, ty2 = _wheel_xy(placed_lon, asc_lon, r_lot - 7.0)
        lines.append(
            f'<line x1="{tx1:.2f}" y1="{ty1:.2f}" x2="{tx2:.2f}" y2="{ty2:.2f}" '
            f'stroke="{t["gold_hairline"]}" stroke-width="0.65" stroke-opacity="0.5"/>'
        )
        lx, ly = _wheel_xy(placed_lon, asc_lon, r_lot)
        pos_str = str(info.get("pos", _format_deg_min(raw_lon)))
        lines.append("<g>")
        lines.append(f"<title>{xml_escape(f'Lot of {name}: {pos_str}')}</title>")
        lines.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="10.5" fill="{t["gold_hairline"]}">{xml_escape(glyph)}</text>'
        )
        lines.append(
            f'<text x="{lx + 7.5:.2f}" y="{ly + 4.0:.2f}" text-anchor="start" '
            f'dominant-baseline="central" font-size="6.8" fill="{t["muted"]}">'
            f'{xml_escape(short)}</text>'
        )
        lines.append("</g>")
    lines.append("</g>")
    return lines


def _resolve_endpoint_lon(
    name: str,
    positions: dict[str, dict[str, Any]],
    angles: dict[str, Any],
    lots: dict[str, dict[str, Any]],
) -> float | None:
    if name in positions:
        return float(positions[name]["lon"])
    lon = _angle_lon(angles, name)
    if lon is not None:
        return lon
    if name in lots:
        return float(lots[name]["lon"])
    return None


def _render_natal_aspects(
    t: dict[str, Any],
    aspects: Sequence[dict[str, Any]],
    positions: dict[str, dict[str, Any]],
    angles: dict[str, Any],
    lots: dict[str, dict[str, Any]],
    asc_lon: float,
    *,
    r_aspect: float,
    show_outer: bool,
) -> list[str]:
    lines = ['<g id="aspect-web">']
    for asp in aspects:
        a = str(asp.get("a", ""))
        b = str(asp.get("b", ""))
        if not show_outer and (a in _OUTER_SET or b in _OUTER_SET):
            continue
        lon_a = _resolve_endpoint_lon(a, positions, angles, lots)
        lon_b = _resolve_endpoint_lon(b, positions, angles, lots)
        if lon_a is None or lon_b is None:
            continue

        kind = str(asp.get("kind", ""))
        color = t["aspects"].get(kind, t["muted"])
        is_dashed = bool(asp.get("out_of_sign", False)) or not bool(asp.get("within_orb", True))
        dash_attr = ' stroke-dasharray="4 4"' if is_dashed else ""
        opacity = "0.5" if is_dashed else "0.8"
        width = "0.95" if is_dashed else "1.25"

        x1, y1 = _wheel_xy(lon_a, asc_lon, r_aspect - 2.0)
        x2, y2 = _wheel_xy(lon_b, asc_lon, r_aspect - 2.0)
        orb = asp.get("orb", "")
        title_txt = f"{a} {kind} {b} (orb {orb}°)"
        lines.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-opacity="{opacity}"{dash_attr}>'
            f"<title>{xml_escape(title_txt)}</title></line>"
        )
    lines.append("</g>")
    return lines


def _render_biwheel_aspects(
    t: dict[str, Any],
    aspects: Sequence[dict[str, Any]],
    asc_lon: float,
    *,
    r_aspect: float,
    show_outer: bool,
) -> list[str]:
    lines = ['<g id="biwheel-aspects">']
    for asp in aspects:
        t_name = str(asp.get("transit", ""))
        n_name = str(asp.get("natal", ""))
        if not show_outer and (t_name in _OUTER_SET or n_name in _OUTER_SET):
            continue
        t_lon = asp.get("transit_lon")
        n_lon = asp.get("natal_lon")
        if t_lon is None or n_lon is None:
            continue

        kind = str(asp.get("aspect", ""))
        color = t["aspects"].get(kind, t["muted"])
        applying = bool(asp.get("applying", True))
        dash_attr = "" if applying else ' stroke-dasharray="4 3"'
        opacity = "0.82" if applying else "0.52"
        width = "1.25" if applying else "0.95"

        x1, y1 = _wheel_xy(float(t_lon), asc_lon, r_aspect - 2.0)
        x2, y2 = _wheel_xy(float(n_lon), asc_lon, r_aspect - 2.0)
        orb = asp.get("orb", "")
        state = "applying" if applying else "separating"
        title_txt = f"Tr {t_name} {kind} Na {n_name} ({orb}° {state})"
        lines.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-opacity="{opacity}"{dash_attr}>'
            f"<title>{xml_escape(title_txt)}</title></line>"
        )
    lines.append("</g>")
    return lines


def _render_synastry_aspects(
    t: dict[str, Any],
    aspects: Sequence[Any],
    asc_lon: float,
    *,
    r_aspect: float,
    name_a: str,
    name_b: str,
) -> list[str]:
    lines = ['<g id="synastry-aspects">']
    for asp in aspects:
        color = t["aspects"].get(asp.kind, t["muted"])
        dash_attr = ' stroke-dasharray="4 4"' if asp.out_of_sign else ""
        opacity = "0.52" if asp.out_of_sign else "0.82"
        width = "0.95" if asp.out_of_sign else "1.25"

        x1, y1 = _wheel_xy(float(asp.a_lon), asc_lon, r_aspect - 2.0)
        x2, y2 = _wheel_xy(float(asp.b_lon), asc_lon, r_aspect - 2.0)
        title_txt = f"{name_a} {asp.a} {asp.kind} {name_b} {asp.b} ({asp.orb}°)"
        lines.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-opacity="{opacity}"{dash_attr}>'
            f"<title>{xml_escape(title_txt)}</title></line>"
        )
    lines.append("</g>")
    return lines


def _render_corner_legend(
    t: dict[str, Any],
    payload: dict[str, Any],
    *,
    subtitle_right: str,
    transit_iso: str | None = None,
    partner_line: str | None = None,
    ring_key: tuple[str, str] | None = None,
) -> list[str]:
    meta = payload.get("meta") or {}
    houses = payload.get("houses") or {}
    settings = meta.get("settings") or {}

    name = str(meta.get("name", "Chart"))
    local_time = str(meta.get("local_time", ""))
    lat = meta.get("lat")
    lon = meta.get("lon")
    coord = f"{lat:.2f}°, {lon:.2f}°" if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) else ""
    sys_name = str(houses.get("system_name", houses.get("system_used", "")))
    zodiac = str(settings.get("zodiac", "tropical")).capitalize()
    ayan = settings.get("ayanamsa")
    zodiac_label = f"{zodiac} ({ayan})" if ayan else zodiac
    perspective = str(settings.get("perspective", "geocentric")).capitalize()
    is_reversed = bool(houses.get("reversed", False))
    is_gauquelin = bool(houses.get("is_gauquelin", False))

    lines = ['<g id="corner-legend">']
    # Top-left header
    lines.append(
        f'<text x="24" y="30" font-size="14" font-weight="700" fill="{t["ink"]}">'
        f"{xml_escape(name)}</text>"
    )
    sub_left = " · ".join(part for part in (local_time, coord) if part)
    lines.append(
        f'<text x="24" y="47" font-size="9.5" fill="{t["muted"]}">'
        f"{xml_escape(sub_left)}</text>"
    )
    extra_left = partner_line if partner_line else (f"Transit: {transit_iso}" if transit_iso else None)
    if extra_left:
        lines.append(
            f'<text x="24" y="62" font-size="9.5" font-weight="600" fill="{t["transit"]}">'
            f"{xml_escape(extra_left)}</text>"
        )

    # Top-right header
    lines.append(
        f'<text x="876" y="30" text-anchor="end" font-size="11" font-weight="600" '
        f'fill="{t["accent"]}">{xml_escape(sys_name)}</text>'
    )
    lines.append(
        f'<text x="876" y="46" text-anchor="end" font-size="9.5" fill="{t["muted"]}">'
        f"{xml_escape(f'{zodiac_label} · {perspective} · {subtitle_right}')}</text>"
    )

    badge_text: str | None = None
    if is_gauquelin:
        badge_text = "Gauquelin 36-sector"
    elif is_reversed:
        badge_text = "Polar reversed cusps"

    if badge_text:
        badge_y = 56
        lines.append(
            f'<rect x="738" y="{badge_y}" width="138" height="19" rx="2" '
            f'fill="{t["elevated"]}" stroke="{t["accent"]}" stroke-width="0.9"/>'
        )
        lines.append(
            f'<text x="807" y="{badge_y + 10}" text-anchor="middle" '
            f'dominant-baseline="central" font-size="8.8" font-weight="600" '
            f'fill="{t["accent"]}">{xml_escape(badge_text)}</text>'
        )

    # Bottom-left aspect key
    aspect_order = ("conjunction", "trine", "sextile", "square", "opposition")
    x_cur = 24.0
    for kind in aspect_order:
        col = t["aspects"].get(kind, t["muted"])
        glyph = ASPECT_GLYPHS.get(kind, "*")
        lines.append(
            f'<text x="{x_cur:.1f}" y="876" font-size="10.5" fill="{col}">'
            f"{xml_escape(f'{glyph} {kind.capitalize()}')}</text>"
        )
        x_cur += 74.0

    # Bottom-right label / biwheel ring key
    effective_key = ring_key if ring_key else (("Inner: Natal", "■ Outer: Transit") if transit_iso else None)
    if effective_key:
        inner_lbl, outer_lbl = effective_key
        lines.append(
            f'<text x="876" y="861" text-anchor="end" font-size="9.5" fill="{t["ink"]}">'
            f'{xml_escape(inner_lbl)}  <tspan fill="{t["transit"]}">{xml_escape(outer_lbl)}</tspan></text>'
        )
    theme_label = str(t["label"])
    lines.append(
        f'<text x="876" y="877" text-anchor="end" font-size="9" fill="{t["muted"]}">'
        f'{xml_escape(f"horoskopos-studio · {theme_label}")}</text>'
    )
    lines.append("</g>")
    return lines


def render_natal_svg(
    payload_or_subject: Subject | dict[str, Any],
    *,
    theme: str = "astrolabe",
    aspect_mode: str = "degree",
    show_lots: bool = True,
    show_outer: bool = True,
    width: int = 900,
    height: int = 900,
) -> str:
    """Render a standalone 900x900 natal wheel SVG from a ``Subject`` or ``chart_payload()``."""
    if aspect_mode not in _ASPECT_MODE_KEYS:
        raise ValueError(
            f"Unknown aspect_mode {aspect_mode!r}; expected one of {tuple(_ASPECT_MODE_KEYS)}"
        )
    t = _get_theme(theme)
    payload = _coerce_payload(payload_or_subject, include_vedic=False)

    angles = payload.get("angles") or {}
    houses = payload.get("houses") or {}
    positions = payload.get("positions") or {}
    trad = payload.get("traditional") or {}
    lots = (trad.get("lots") or {}) if show_lots else {}
    aspects = trad.get(_ASPECT_MODE_KEYS[aspect_mode]) or []
    asc_lon = _angle_lon(angles, "ASC", 0.0) or 0.0

    lines = _svg_open(900, 900, width, height)
    lines.extend(_render_backdrop(t, size=900, is_wheel=True))
    lines.extend(
        _render_zodiac_ring(
            t,
            asc_lon,
            r_inner=352.0,
            r_outer=408.0,
            r_glyph=388.0,
            r_abbr=368.0,
        )
    )
    lines.extend(
        _render_houses_and_angles(
            t,
            houses,
            angles,
            asc_lon,
            r_inner=184.0,
            r_num_ring_outer=252.0,
            r_cusp_outer=352.0,
            r_num=235.0,
            r_angle_tip=418.0,
            r_angle_label=433.0,
        )
    )
    if show_lots and lots:
        lines.extend(_render_lots_ring(t, lots, asc_lon, r_inner=184.0, r_lot=202.0))
    lines.extend(
        _render_natal_aspects(
            t,
            aspects,
            positions,
            angles,
            lots,
            asc_lon,
            r_aspect=184.0,
            show_outer=show_outer,
        )
    )
    lines.extend(
        _render_planet_ring(
            t,
            positions,
            asc_lon,
            group_id="natal-planets",
            show_outer=show_outer,
            r_tick_edge=352.0,
            r_glyph=308.0,
            r_label=276.0,
            min_sep_deg=8.5,
            glyph_color=t["ink"],
            tick_inward=True,
        )
    )
    lines.extend(
        _render_corner_legend(
            t,
            payload,
            subtitle_right=f"Aspects: {aspect_mode}",
        )
    )
    lines.append("</svg>")
    return "\n".join(lines)


def _render_biwheel_frame(
    t: dict[str, Any],
    houses: dict[str, Any],
    angles: dict[str, Any],
    asc_lon: float,
    width: int,
    height: int,
) -> list[str]:
    lines = _svg_open(900, 900, width, height)
    lines.extend(_render_backdrop(t, size=900, is_wheel=True))
    # Outer ring boundary (r = 398..436)
    lines.append(
        f'<circle cx="450" cy="450" r="436.0" fill="none" '
        f'stroke="{t["transit"]}" stroke-width="1.1" stroke-opacity="0.45"/>'
    )
    lines.append(
        f'<circle cx="450" cy="450" r="398.0" fill="none" '
        f'stroke="{t["hairline"]}" stroke-width="0.7" stroke-opacity="0.6"/>'
    )
    lines.extend(
        _render_zodiac_ring(
            t,
            asc_lon,
            r_inner=342.0,
            r_outer=394.0,
            r_glyph=374.0,
            r_abbr=357.0,
        )
    )
    lines.extend(
        _render_houses_and_angles(
            t,
            houses,
            angles,
            asc_lon,
            r_inner=186.0,
            r_num_ring_outer=214.0,
            r_cusp_outer=342.0,
            r_num=200.0,
            r_angle_tip=394.0,
            r_angle_label=444.0,
        )
    )
    return lines


def _render_biwheel_planets(
    t: dict[str, Any],
    inner_positions: dict[str, dict[str, Any]],
    outer_positions: dict[str, dict[str, Any]],
    asc_lon: float,
    *,
    show_outer: bool,
    inner_group_id: str,
    outer_group_id: str,
) -> list[str]:
    lines = _render_planet_ring(
        t,
        inner_positions,
        asc_lon,
        group_id=inner_group_id,
        show_outer=show_outer,
        r_tick_edge=342.0,
        r_glyph=304.0,
        r_label=274.0,
        min_sep_deg=8.5,
        glyph_color=t["ink"],
        glyph_size=15,
        label_size=8.0,
        tick_inward=True,
    )
    lines.extend(
        _render_planet_ring(
            t,
            outer_positions,
            asc_lon,
            group_id=outer_group_id,
            show_outer=show_outer,
            r_tick_edge=394.0,
            r_glyph=413.0,
            r_label=429.0,
            min_sep_deg=8.0,
            glyph_color=t["transit"],
            glyph_size=14,
            label_size=7.8,
            tick_inward=False,
        )
    )
    return lines


def render_biwheel_svg(
    payload_or_subject: Subject | dict[str, Any],
    transit_dt: datetime | str | None = None,
    *,
    theme: str = "astrolabe",
    show_outer: bool = True,
    width: int = 900,
    height: int = 900,
) -> str:
    """Render a standalone 900x900 natal + transit biwheel SVG."""
    t = _get_theme(theme)
    payload = _coerce_payload(payload_or_subject, transit_dt=transit_dt, include_vedic=False)

    angles = payload.get("angles") or {}
    houses = payload.get("houses") or {}
    positions = payload.get("positions") or {}
    transit = payload.get("transit") or {}
    transit_positions = transit.get("positions") or {}
    transit_aspects = transit.get("aspects") or []
    transit_iso = str(transit.get("iso", ""))
    asc_lon = _angle_lon(angles, "ASC", 0.0) or 0.0

    lines = _render_biwheel_frame(t, houses, angles, asc_lon, width, height)
    lines.extend(
        _render_biwheel_aspects(
            t,
            transit_aspects,
            asc_lon,
            r_aspect=186.0,
            show_outer=show_outer,
        )
    )
    lines.extend(
        _render_biwheel_planets(
            t,
            positions,
            transit_positions,
            asc_lon,
            show_outer=show_outer,
            inner_group_id="natal-planets",
            outer_group_id="transit-planets",
        )
    )
    lines.extend(
        _render_corner_legend(
            t,
            payload,
            subtitle_right="Biwheel Transits",
            transit_iso=transit_iso,
        )
    )
    lines.append("</svg>")
    return "\n".join(lines)


def render_synastry_svg(
    a: Subject,
    b: Subject,
    *,
    theme: str = "astrolabe",
    show_outer: bool = True,
    width: int = 900,
    height: int = 900,
) -> str:
    """Render a standalone 900x900 synastry biwheel SVG (inner = ``a``, outer = ``b``)."""
    from horoskopos.relationships import synastry

    t = _get_theme(theme)
    payload_a = _coerce_payload(a, include_vedic=False)
    payload_b = _coerce_payload(b, include_vedic=False)
    rel = synastry(a, b, include_outer=show_outer)

    angles_a = payload_a.get("angles") or {}
    houses_a = payload_a.get("houses") or {}
    positions_a = payload_a.get("positions") or {}
    positions_b = payload_b.get("positions") or {}
    meta_a = payload_a.get("meta") or {}
    meta_b = payload_b.get("meta") or {}
    name_a = str(meta_a.get("name", a.name))
    name_b = str(meta_b.get("name", b.name))
    b_time = str(meta_b.get("local_time", b.local.isoformat()))
    b_lat, b_lon = meta_b.get("lat"), meta_b.get("lon")
    b_coord = (
        f"{b_lat:.2f}°, {b_lon:.2f}°"
        if isinstance(b_lat, (int, float)) and isinstance(b_lon, (int, float))
        else ""
    )
    partner_line = " · ".join(part for part in (f"Partner: {name_b}", b_time, b_coord) if part)
    asc_lon = _angle_lon(angles_a, "ASC", 0.0) or 0.0

    lines = _render_biwheel_frame(t, houses_a, angles_a, asc_lon, width, height)
    lines.extend(
        _render_synastry_aspects(
            t,
            rel["aspects"],
            asc_lon,
            r_aspect=186.0,
            name_a=name_a,
            name_b=name_b,
        )
    )
    lines.extend(
        _render_biwheel_planets(
            t,
            positions_a,
            positions_b,
            asc_lon,
            show_outer=show_outer,
            inner_group_id="synastry-inner-planets",
            outer_group_id="synastry-outer-planets",
        )
    )
    lines.extend(
        _render_corner_legend(
            t,
            payload_a,
            subtitle_right="Synastry Biwheel",
            partner_line=partner_line,
            ring_key=(f"Inner: {name_a}", f"■ Outer: {name_b}"),
        )
    )
    lines.append("</svg>")
    return "\n".join(lines)


def _vedic_planet_tokens(
    planets: Sequence[dict[str, Any]],
    d1_retro_map: dict[str, bool],
    *,
    show_degrees: bool,
) -> list[tuple[str, bool]]:
    tokens: list[tuple[str, bool]] = []
    for p in planets:
        body = str(p.get("body", ""))
        abbr = VEDIC_ABBR.get(body, body[:2])
        retro = bool(p.get("retrograde", d1_retro_map.get(body, False)))
        parts = [abbr]
        if show_degrees and "sign_degrees" in p:
            deg = float(p["sign_degrees"])
            parts.append(f"{int(deg):02d}°")
        if retro:
            parts.append("(R)")
        tokens.append((" ".join(parts), retro))
    return tokens


def _vedic_north_polygons(x0: float, y0: float, s: float) -> list[dict[str, Any]]:
    """Return 12 exact North Indian house polygons (H1 top diamond CCW to H12)."""
    x1 = x0 + s
    y1 = y0 + s
    xm = x0 + s / 2.0
    ym = y0 + s / 2.0
    q = s / 4.0

    top = (xm, y0)
    left = (x0, ym)
    bottom = (xm, y1)
    right = (x1, ym)
    center = (xm, ym)

    tl_mid = (x0 + q, y0 + q)
    bl_mid = (x0 + q, y1 - q)
    br_mid = (x1 - q, y1 - q)
    tr_mid = (x1 - q, y0 + q)

    tl = (x0, y0)
    bl = (x0, y1)
    br = (x1, y1)
    tr = (x1, y0)

    return [
        {"house": 1, "pts": [top, tl_mid, center, tr_mid], "rashi_xy": (xm, ym - 24.0), "body_xy": (xm, y0 + q - 4.0), "max_w": 115.0},
        {"house": 2, "pts": [tl, top, tl_mid], "rashi_xy": (x0 + q, y0 + q - 18.0), "body_xy": (x0 + q, y0 + 26.0), "max_w": 92.0},
        {"house": 3, "pts": [tl, tl_mid, left], "rashi_xy": (x0 + q - 20.0, y0 + q), "body_xy": (x0 + 36.0, y0 + q), "max_w": 66.0},
        {"house": 4, "pts": [left, bl_mid, center, tl_mid], "rashi_xy": (xm - 24.0, ym), "body_xy": (x0 + q - 4.0, ym), "max_w": 110.0},
        {"house": 5, "pts": [left, bl, bl_mid], "rashi_xy": (x0 + q - 20.0, y1 - q), "body_xy": (x0 + 36.0, y1 - q), "max_w": 66.0},
        {"house": 6, "pts": [bl_mid, bl, bottom], "rashi_xy": (x0 + q, y1 - q + 18.0), "body_xy": (x0 + q, y1 - 28.0), "max_w": 92.0},
        {"house": 7, "pts": [bottom, br_mid, center, bl_mid], "rashi_xy": (xm, ym + 24.0), "body_xy": (xm, y1 - q + 4.0), "max_w": 115.0},
        {"house": 8, "pts": [bottom, br, br_mid], "rashi_xy": (x1 - q, y1 - q + 18.0), "body_xy": (x1 - q, y1 - 28.0), "max_w": 92.0},
        {"house": 9, "pts": [br_mid, br, right], "rashi_xy": (x1 - q + 20.0, y1 - q), "body_xy": (x1 - 36.0, y1 - q), "max_w": 66.0},
        {"house": 10, "pts": [right, tr_mid, center, br_mid], "rashi_xy": (xm + 24.0, ym), "body_xy": (x1 - q + 4.0, ym), "max_w": 110.0},
        {"house": 11, "pts": [tr_mid, tr, right], "rashi_xy": (x1 - q + 20.0, y0 + q), "body_xy": (x1 - 36.0, y0 + q), "max_w": 66.0},
        {"house": 12, "pts": [top, tr, tr_mid], "rashi_xy": (x1 - q, y0 + q - 18.0), "body_xy": (x1 - q, y0 + 26.0), "max_w": 92.0},
    ]


def _render_vedic_north(
    t: dict[str, Any],
    payload: dict[str, Any],
    vedic: dict[str, Any],
    divisional: str,
) -> list[str]:
    div = vedic[divisional]
    houses = div["houses"]
    planets = div["planets"]
    d1_retro = {str(p["body"]): bool(p.get("retrograde", False)) for p in vedic["d1"]["planets"]}

    by_house: dict[int, list[dict[str, Any]]] = {i: [] for i in range(1, 13)}
    for p in planets:
        by_house[int(p["house"])].append(p)

    meta = payload.get("meta") or {}
    name = str(meta.get("name", "Chart"))
    ayan = vedic.get("ayanamsa") or {}
    ayan_str = f"{ayan.get('name', 'lahiri').capitalize()} {ayan.get('value', 0.0):.2f}°"
    asc = div["ascendant"]
    div_title = "D1 Rashi" if divisional == "d1" else "D9 Navamsa"
    lagna_sub = f"Lagna: {asc['sign']}"
    if divisional == "d1" and "dms" in asc:
        lagna_sub += f" {asc['dms']} · {asc.get('nakshatra', '')} P{asc.get('pada', '')}"

    x0, y0, s = 40.0, 68.0, 540.0
    polys = _vedic_north_polygons(x0, y0, s)
    border_col = t["gold_hairline"] if t["mode"] == "dark" else t["ink"]

    lines = ['<g id="vedic-north">']
    # Header bar
    lines.append(
        f'<text x="40" y="34" font-size="14" font-weight="700" fill="{t["ink"]}">'
        f"{xml_escape(name)}: {xml_escape(div_title)}</text>"
    )
    lines.append(
        f'<text x="40" y="52" font-size="10" fill="{t["muted"]}">'
        f"{xml_escape(lagna_sub)}</text>"
    )
    lines.append(
        f'<text x="580" y="34" text-anchor="end" font-size="10" font-weight="600" '
        f'fill="{t["accent"]}">North Indian Kundali</text>'
    )
    lines.append(
        f'<text x="580" y="52" text-anchor="end" font-size="9.5" fill="{t["muted"]}">'
        f"Ayanamsa: {xml_escape(ayan_str)}</text>"
    )

    # House polygons
    for poly in polys:
        h_num = poly["house"]
        h_info = houses[h_num - 1]
        rashi_num = SIGNS.index(h_info["sign"]) + 1
        pts_attr = " ".join(f"{px:.1f},{py:.1f}" for px, py in poly["pts"])
        fill = t["elevated"] if h_num == 1 else t["panel"]
        fill_op = "0.95" if h_num == 1 else "0.75"
        lines.append(
            f'<polygon points="{pts_attr}" fill="{fill}" fill-opacity="{fill_op}" '
            f'stroke="{border_col}" stroke-width="1.25"/>'
        )
        rx, ry = poly["rashi_xy"]
        lines.append(
            f'<text x="{rx:.1f}" y="{ry:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="10.5" font-weight="700" fill="{t["accent"]}">{rashi_num}</text>'
        )
        if h_num == 1:
            lines.append(
                f'<text x="{x0 + s / 2.0:.1f}" y="{y0 + 36.0:.1f}" text-anchor="middle" '
                f'dominant-baseline="central" font-size="9.5" font-weight="700" '
                f'letter-spacing="0.6" fill="{t["accent"]}">Lagna</text>'
            )

        tokens = _vedic_planet_tokens(
            by_house[h_num],
            d1_retro,
            show_degrees=(divisional == "d1"),
        )
        if tokens:
            bx, by = poly["body_xy"]
            if len(tokens) <= 3:
                rows = [tokens]
            else:
                mid = (len(tokens) + 1) // 2
                rows = [tokens[:mid], tokens[mid:]]
            # Stack compactly inside triangle/diamond
            line_h = 14.0
            start_y = by - ((len(tokens) - 1) * line_h) / 2.0 if len(tokens) <= 3 else by - 11.0
            if len(tokens) <= 3:
                for row_idx, (tok, retro) in enumerate(tokens):
                    col = t["retrograde"] if retro else t["ink"]
                    y_pos = start_y + row_idx * line_h + (8.0 if h_num == 1 else 0.0)
                    lines.append(
                        f'<text x="{bx:.1f}" y="{y_pos:.1f}" text-anchor="middle" '
                        f'dominant-baseline="central" font-size="10.5" font-weight="600" '
                        f'fill="{col}">{xml_escape(tok)}</text>'
                    )
            else:
                for r_idx, row_tokens in enumerate(rows):
                    row_txt = "  ".join(tok for tok, _ in row_tokens)
                    y_pos = start_y + r_idx * 15.0 + (8.0 if h_num == 1 else 0.0)
                    has_retro = any(retro for _, retro in row_tokens)
                    col = t["retrograde"] if (has_retro and len(row_tokens) == 1) else t["ink"]
                    lines.append(
                        f'<text x="{bx:.1f}" y="{y_pos:.1f}" text-anchor="middle" '
                        f'dominant-baseline="central" font-size="9.2" font-weight="600" '
                        f'fill="{col}">{xml_escape(row_txt)}</text>'
                    )

    lines.append(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{s:.1f}" height="{s:.1f}" '
        f'fill="none" stroke="{border_col}" stroke-width="2.0"/>'
    )
    lines.append("</g>")
    return lines


def _render_vedic_south(
    t: dict[str, Any],
    payload: dict[str, Any],
    vedic: dict[str, Any],
    divisional: str,
) -> list[str]:
    div = vedic[divisional]
    planets = div["planets"]
    d1_retro = {str(p["body"]): bool(p.get("retrograde", False)) for p in vedic["d1"]["planets"]}

    by_sign: dict[str, list[dict[str, Any]]] = {s: [] for s in SIGNS}
    for p in planets:
        by_sign[str(p["sign"])].append(p)

    meta = payload.get("meta") or {}
    name = str(meta.get("name", "Chart"))
    ayan = vedic.get("ayanamsa") or {}
    ayan_str = f"{ayan.get('name', 'lahiri').capitalize()} {ayan.get('value', 0.0):.2f}°"
    asc = div["ascendant"]
    lagna_sign = str(asc["sign"])
    div_title = "D1 Rashi" if divisional == "d1" else "D9 Navamsa"

    x0, y0, cell = 40.0, 40.0, 140.0
    border_col = t["gold_hairline"] if t["mode"] == "dark" else t["ink"]

    lines = ['<g id="vedic-south">']
    for sign, (col_idx, row_idx) in _SOUTH_GRID_COORDS.items():
        cx0 = x0 + col_idx * cell
        cy0 = y0 + row_idx * cell
        is_lagna = sign == lagna_sign
        fill = t["elevated"] if is_lagna else t["panel"]
        lines.append(
            f'<rect x="{cx0:.1f}" y="{cy0:.1f}" width="{cell:.1f}" height="{cell:.1f}" '
            f'fill="{fill}" stroke="{border_col}" stroke-width="1.3"/>'
        )
        if is_lagna:
            # Diagonal corner slash on the Lagna square + Asc
            lines.append(
                f'<line x1="{cx0:.1f}" y1="{cy0 + 28.0:.1f}" x2="{cx0 + 28.0:.1f}" y2="{cy0:.1f}" '
                f'stroke="{t["accent"]}" stroke-width="1.6"/>'
            )
            lines.append(
                f'<line x1="{cx0:.1f}" y1="{cy0 + 34.0:.1f}" x2="{cx0 + 34.0:.1f}" y2="{cy0:.1f}" '
                f'stroke="{t["accent"]}" stroke-width="1.0" stroke-opacity="0.75"/>'
            )
            lines.append(
                f'<text x="{cx0 + 34.0:.1f}" y="{cy0 + 17.0:.1f}" font-size="10" '
                f'font-weight="700" fill="{t["accent"]}">Asc</text>'
            )

        # Sign glyph + abbr in top-right of cell
        elem_col = t["elements"][SIGN_ELEMENTS[sign]]
        lines.append(
            f'<text x="{cx0 + cell - 8.0:.1f}" y="{cy0 + 16.0:.1f}" text-anchor="end" '
            f'font-size="10.5" fill="{elem_col}">'
            f'{SIGN_GLYPHS[sign]} {xml_escape(SIGN_ABBR[sign])}</text>'
        )

        tokens = _vedic_planet_tokens(
            by_sign[sign],
            d1_retro,
            show_degrees=(divisional == "d1"),
        )
        for idx, (tok, retro) in enumerate(tokens):
            p_col = t["retrograde"] if retro else t["ink"]
            if len(tokens) <= 4:
                tx = cx0 + cell / 2.0
                ty = cy0 + 44.0 + idx * 20.0
                anchor = "middle"
                fs = "11"
            else:
                col_sub = idx % 2
                row_sub = idx // 2
                tx = cx0 + (38.0 if col_sub == 0 else 102.0)
                ty = cy0 + 42.0 + row_sub * 19.0
                anchor = "middle"
                fs = "9.8"
            lines.append(
                f'<text x="{tx:.1f}" y="{ty:.1f}" text-anchor="{anchor}" '
                f'dominant-baseline="central" font-size="{fs}" font-weight="600" '
                f'fill="{p_col}">{xml_escape(tok)}</text>'
            )

    # Central 2x2 sanctuary
    sx0, sy0, sw = x0 + cell, y0 + cell, cell * 2.0
    lines.append(
        f'<rect x="{sx0:.1f}" y="{sy0:.1f}" width="{sw:.1f}" height="{sw:.1f}" '
        f'fill="{t["wheel_bg"]}" stroke="{border_col}" stroke-width="1.6"/>'
    )
    scx, scy = sx0 + sw / 2.0, sy0 + sw / 2.0
    lines.append(
        f'<text x="{scx:.1f}" y="{scy - 56.0:.1f}" text-anchor="middle" '
        f'font-size="15" font-weight="700" fill="{t["ink"]}">{xml_escape(name)}</text>'
    )
    lines.append(
        f'<text x="{scx:.1f}" y="{scy - 32.0:.1f}" text-anchor="middle" '
        f'font-size="12" font-weight="700" fill="{t["accent"]}">{xml_escape(div_title)}</text>'
    )
    lines.append(
        f'<text x="{scx:.1f}" y="{scy - 12.0:.1f}" text-anchor="middle" '
        f'font-size="10" fill="{t["muted"]}">South Indian Chart</text>'
    )
    lagna_line = f"Lagna: {lagna_sign}"
    if divisional == "d1" and "dms" in asc:
        lagna_line += f" {asc['dms']}"
    lines.append(
        f'<text x="{scx:.1f}" y="{scy + 16.0:.1f}" text-anchor="middle" '
        f'font-size="11" font-weight="600" fill="{t["ink"]}">{xml_escape(lagna_line)}</text>'
    )
    if divisional == "d1" and asc.get("nakshatra"):
        nak_line = f"{asc['nakshatra']} (Pada {asc.get('pada', '')})"
        lines.append(
            f'<text x="{scx:.1f}" y="{scy + 36.0:.1f}" text-anchor="middle" '
            f'font-size="10" fill="{t["muted"]}">{xml_escape(nak_line)}</text>'
        )
    lines.append(
        f'<text x="{scx:.1f}" y="{scy + 60.0:.1f}" text-anchor="middle" '
        f'font-size="10" fill="{t["muted"]}">Ayanamsa: {xml_escape(ayan_str)}</text>'
    )
    if meta.get("local_time"):
        lines.append(
            f'<text x="{scx:.1f}" y="{scy + 80.0:.1f}" text-anchor="middle" '
            f'font-size="8.8" fill="{t["muted"]}">{xml_escape(str(meta["local_time"]))}</text>'
        )

    lines.append(
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{cell * 4.0:.1f}" height="{cell * 4.0:.1f}" '
        f'fill="none" stroke="{border_col}" stroke-width="2.0"/>'
    )
    lines.append("</g>")
    return lines


def render_vedic_svg(
    payload_or_subject: Subject | dict[str, Any],
    *,
    style: str = "north",
    divisional: str = "d1",
    theme: str = "astrolabe",
    width: int = 640,
    height: int = 640,
) -> str:
    """Render a standalone 640x640 Vedic chart SVG (North Indian diamond or South Indian square)."""
    if style not in ("north", "south"):
        raise ValueError(f"Unknown Vedic chart style {style!r}; expected 'north' or 'south'")
    if divisional not in ("d1", "d9"):
        raise ValueError(f"Unknown divisional chart {divisional!r}; expected 'd1' or 'd9'")

    t = _get_theme(theme)
    payload = _coerce_payload(payload_or_subject, include_vedic=True)
    vedic = payload.get("vedic")
    if not vedic:
        raise ValueError("Vedic chart data is unavailable in payload (heliocentric or disabled).")

    lines = _svg_open(640, 640, width, height)
    lines.extend(_render_backdrop(t, size=640, is_wheel=False))
    if style == "north":
        lines.extend(_render_vedic_north(t, payload, vedic, divisional))
    else:
        lines.extend(_render_vedic_south(t, payload, vedic, divisional))
    lines.append("</svg>")
    return "\n".join(lines)


__all__ = [
    "render_natal_svg",
    "render_biwheel_svg",
    "render_synastry_svg",
    "render_vedic_svg",
]
