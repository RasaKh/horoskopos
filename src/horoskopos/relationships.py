# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Synastry, composite, and Davison relationship charts on top of ``Subject``.

    from horoskopos import Subject
    from horoskopos.relationships import synastry, composite, davison, to_markdown

    rel = synastry(a, b)
    comp = composite(a, b)
    dav = davison(a, b)
    print(to_markdown(rel))
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from horoskopos_core.time import jd_ut_to_datetime

from horoskopos.subject import Settings, Subject
from horoskopos.traditional import (
    ASPECT_ANGLE,
    DOMICILE,
    EXALTATION,
    MOIETY,
    OUTER,
    SIGN_ASPECT,
    SIGNS,
    TRAD,
    Traditional,
    sep,
    sign_of,
)

_LUMINARIES_AND_ANGLES = frozenset({"Sun", "Moon", "ASC", "MC"})


@dataclass(frozen=True)
class SynastryAspect:
    """An inter-chart or composite degree aspect."""

    a: str
    b: str
    kind: str
    angle: int
    orb: float
    max_orb: float
    out_of_sign: bool = False
    a_lon: float = 0.0
    b_lon: float = 0.0


@dataclass(frozen=True)
class HouseOverlay:
    """Placement of one chart's point inside the partner's houses."""

    point: str
    lon: float
    sign: str
    degree: float
    whole_sign_house: int
    quadrant_house: int | None


@dataclass(frozen=True)
class CompositePoint:
    """Midpoint longitude and metadata for one composite point or angle."""

    name: str
    lon: float
    sign: str
    degree: float
    house: int | None = None
    separation: float = 0.0
    ambiguous: bool = False


def _exaltation_lord(sign: int) -> str | None:
    for planet, (ex_sign, _) in EXALTATION.items():
        if ex_sign == sign:
            return planet
    return None


def _modern_orb_limit(a: str, b: str, angle: int) -> float:
    has_primary = a in _LUMINARIES_AND_ANGLES or b in _LUMINARIES_AND_ANGLES
    if angle in (0, 180):
        return 6.0 if has_primary else 5.0
    if angle in (90, 120):
        return 5.0 if has_primary else 4.0
    return 4.0 if has_primary else 3.0


def _allowed_orb(a: str, b: str, angle: int, orbs: str) -> float:
    if orbs == "modern":
        return _modern_orb_limit(a, b, angle)
    if orbs == "moiety":
        return MOIETY.get(a, 2.5) + MOIETY.get(b, 2.5)
    raise ValueError(f"Unknown orbs mode {orbs!r}; expected 'modern' or 'moiety'")


def _check_aspect(pa: str, la: float, pb: str, lb: float, orbs: str) -> SynastryAspect | None:
    dist = sep(la, lb)
    kind = min(ASPECT_ANGLE, key=lambda k: abs(dist - ASPECT_ANGLE[k]))
    angle = ASPECT_ANGLE[kind]
    orb = abs(dist - angle)
    limit = _allowed_orb(pa, pb, angle, orbs)
    if orb > limit:
        return None
    sd = (sign_of(lb) - sign_of(la)) % 12
    out_of_sign = SIGN_ASPECT.get(sd) != kind
    return SynastryAspect(
        a=pa,
        b=pb,
        kind=kind,
        angle=angle,
        orb=round(orb, 2),
        max_orb=limit,
        out_of_sign=out_of_sign,
        a_lon=round(la % 360.0, 4),
        b_lon=round(lb % 360.0, 4),
    )


def _subject_meta(s: Subject) -> dict[str, Any]:
    return {
        "name": s.name,
        "local_time": s.local.isoformat(),
        "utc": s.utc.isoformat(),
        "lat": s.lat,
        "lon": s.lon,
        "tz": s.tz,
        "house_system": s.settings.house_system,
        "zodiac": s.settings.zodiac,
    }


def _collect_points(
    s: Subject,
    *,
    include_outer: bool,
    include_angles: bool,
    nodes: tuple[str, ...],
    unknown_time: bool,
) -> dict[str, float]:
    pos = s.positions()
    pts: dict[str, float] = {}
    for name in TRAD + (OUTER if include_outer else ()) + nodes:
        if name in pos:
            pts[name] = float(pos[name].lon)
    if include_angles and not unknown_time:
        ang = s.angles()
        pts["ASC"] = float(ang["ASC"])
        pts["MC"] = float(ang["MC"])
    return pts


def _build_overlays(
    src_pts: dict[str, float],
    target: Subject,
    target_asc: float,
) -> dict[str, HouseOverlay]:
    asc_sign = sign_of(target_asc)
    use_quadrant = target.settings.house_system != "W"
    overlays: dict[str, HouseOverlay] = {}
    for name, lon in src_pts.items():
        sg = sign_of(lon)
        wsh = (sg - asc_sign) % 12 + 1
        qh = target.house_of(lon) if use_quadrant else None
        overlays[name] = HouseOverlay(
            point=name,
            lon=round(lon % 360.0, 4),
            sign=SIGNS[sg],
            degree=round(lon % 30.0, 2),
            whole_sign_house=wsh,
            quadrant_house=qh,
        )
    return overlays


def _cross_receptions(pos_a: dict[str, Any], pos_b: dict[str, Any]) -> list[dict[str, Any]]:
    dig_a = {
        p: (DOMICILE[sign_of(pos_a[p].lon)], _exaltation_lord(sign_of(pos_a[p].lon)))
        for p in TRAD
        if p in pos_a
    }
    dig_b = {
        p: (DOMICILE[sign_of(pos_b[p].lon)], _exaltation_lord(sign_of(pos_b[p].lon)))
        for p in TRAD
        if p in pos_b
    }
    out: list[dict[str, Any]] = []
    for pa in dig_a:
        for pb in dig_b:
            if pa == pb:
                continue
            a_in_b = [k for k, lord in zip(("domicile", "exaltation"), dig_a[pa]) if lord == pb]
            b_in_a = [k for k, lord in zip(("domicile", "exaltation"), dig_b[pb]) if lord == pa]
            if not a_in_b and not b_in_a:
                continue
            sd = (sign_of(pos_b[pb].lon) - sign_of(pos_a[pa].lon)) % 12
            in_aspect = SIGN_ASPECT.get(sd)
            if a_in_b and b_in_a:
                out.append(
                    {
                        "type": "mutual",
                        "a_planet": pa,
                        "b_planet": pb,
                        "a_in_b": a_in_b,
                        "b_in_a": b_in_a,
                        "by": sorted(set(a_in_b + b_in_a)),
                        "in_aspect": in_aspect,
                    }
                )
            else:
                if a_in_b and in_aspect:
                    out.append(
                        {
                            "type": "one-way",
                            "receiver_chart": "b",
                            "receiver": pb,
                            "received_chart": "a",
                            "received": pa,
                            "by": a_in_b,
                            "in_aspect": in_aspect,
                        }
                    )
                if b_in_a and in_aspect:
                    out.append(
                        {
                            "type": "one-way",
                            "receiver_chart": "a",
                            "receiver": pa,
                            "received_chart": "b",
                            "received": pb,
                            "by": b_in_a,
                            "in_aspect": in_aspect,
                        }
                    )
    return out


def synastry(
    a: Subject,
    b: Subject,
    *,
    include_outer: bool = True,
    orbs: str = "modern",
    include_angles: bool = True,
    include_nodes: bool = True,
    unknown_time_a: bool = False,
    unknown_time_b: bool = False,
) -> dict[str, Any]:
    """Compute cross-chart aspects, directional house overlays, cross-receptions, and sect comparison."""
    if orbs not in ("modern", "moiety"):
        raise ValueError(f"Unknown orbs mode {orbs!r}; expected 'modern' or 'moiety'")

    aspect_nodes = ("North Node",) if include_nodes else ()
    overlay_nodes = ("North Node", "South Node") if include_nodes else ()

    asp_pts_a = _collect_points(
        a,
        include_outer=include_outer,
        include_angles=include_angles,
        nodes=aspect_nodes,
        unknown_time=unknown_time_a,
    )
    asp_pts_b = _collect_points(
        b,
        include_outer=include_outer,
        include_angles=include_angles,
        nodes=aspect_nodes,
        unknown_time=unknown_time_b,
    )

    aspects: list[SynastryAspect] = []
    for pa, la in asp_pts_a.items():
        for pb, lb in asp_pts_b.items():
            hit = _check_aspect(pa, la, pb, lb, orbs)
            if hit is not None:
                aspects.append(hit)
    aspects.sort(key=lambda item: item.orb)

    ov_pts_a = _collect_points(
        a,
        include_outer=include_outer,
        include_angles=include_angles,
        nodes=overlay_nodes,
        unknown_time=unknown_time_a,
    )
    ov_pts_b = _collect_points(
        b,
        include_outer=include_outer,
        include_angles=include_angles,
        nodes=overlay_nodes,
        unknown_time=unknown_time_b,
    )

    ta = Traditional(a, include_outer=include_outer) if not unknown_time_a else None
    tb = Traditional(b, include_outer=include_outer) if not unknown_time_b else None

    a_in_b = _build_overlays(ov_pts_a, b, tb.asc) if tb is not None else None
    b_in_a = _build_overlays(ov_pts_b, a, ta.asc) if ta is not None else None

    receptions = _cross_receptions(a.positions(), b.positions())

    a_sect = ("day" if ta.is_day else "night") if ta is not None else None
    b_sect = ("day" if tb.is_day else "night") if tb is not None else None
    same_sect = (a_sect == b_sect) if (a_sect is not None and b_sect is not None) else None
    a_chart_ruler = DOMICILE[sign_of(ta.asc)] if ta is not None else None
    b_chart_ruler = DOMICILE[sign_of(tb.asc)] if tb is not None else None

    return {
        "meta": {
            "a": _subject_meta(a),
            "b": _subject_meta(b),
            "orbs": orbs,
            "include_outer": include_outer,
            "include_angles": include_angles,
            "include_nodes": include_nodes,
            "unknown_time_a": unknown_time_a,
            "unknown_time_b": unknown_time_b,
        },
        "aspects": aspects,
        "house_overlays": {
            "a_in_b": a_in_b,
            "b_in_a": b_in_a,
        },
        "receptions": receptions,
        "sect_comparison": {
            "a_sect": a_sect,
            "b_sect": b_sect,
            "same_sect": same_sect,
            "a_chart_ruler": a_chart_ruler,
            "b_chart_ruler": b_chart_ruler,
        },
    }


def _midpoint_lon(la: float, lb: float, method: str) -> tuple[float, float, bool]:
    diff = (lb - la) % 360.0
    mid = (la + diff / 2.0) % 360.0
    if diff > 180.0:
        mid = (mid + 180.0) % 360.0
    if method == "far":
        mid = (mid + 180.0) % 360.0
    dist = sep(la, lb)
    ambiguous = 175.0 <= dist <= 180.0
    return mid % 360.0, dist, ambiguous


def composite(
    a: Subject,
    b: Subject,
    *,
    include_outer: bool = True,
    midpoint_method: str = "near",
    unknown_time: bool = False,
) -> dict[str, Any]:
    """Compute a midpoint composite chart from two ``Subject`` charts."""
    if midpoint_method not in ("near", "far"):
        raise ValueError(f"Unknown midpoint_method {midpoint_method!r}; expected 'near' or 'far'")

    pos_a = a.positions()
    pos_b = b.positions()

    angles: dict[str, CompositePoint] | None = None
    asc_sign: int | None = None
    if not unknown_time:
        ang_a = a.angles()
        ang_b = b.angles()
        asc_lon, asc_sep, asc_amb = _midpoint_lon(ang_a["ASC"], ang_b["ASC"], midpoint_method)
        mc_lon, mc_sep, mc_amb = _midpoint_lon(ang_a["MC"], ang_b["MC"], midpoint_method)
        asc_sign = sign_of(asc_lon)
        angles = {
            "ASC": CompositePoint(
                name="ASC",
                lon=round(asc_lon, 4),
                sign=SIGNS[asc_sign],
                degree=round(asc_lon % 30.0, 2),
                house=1,
                separation=round(asc_sep, 2),
                ambiguous=asc_amb,
            ),
            "MC": CompositePoint(
                name="MC",
                lon=round(mc_lon, 4),
                sign=SIGNS[sign_of(mc_lon)],
                degree=round(mc_lon % 30.0, 2),
                house=(sign_of(mc_lon) - asc_sign) % 12 + 1,
                separation=round(mc_sep, 2),
                ambiguous=mc_amb,
            ),
        }

    point_names = TRAD + (OUTER if include_outer else ()) + ("North Node",)
    points: dict[str, CompositePoint] = {}
    for name in point_names:
        if name not in pos_a or name not in pos_b:
            continue
        mid_lon, dist, ambiguous = _midpoint_lon(pos_a[name].lon, pos_b[name].lon, midpoint_method)
        sg = sign_of(mid_lon)
        house = ((sg - asc_sign) % 12 + 1) if asc_sign is not None else None
        points[name] = CompositePoint(
            name=name,
            lon=round(mid_lon, 4),
            sign=SIGNS[sg],
            degree=round(mid_lon % 30.0, 2),
            house=house,
            separation=round(dist, 2),
            ambiguous=ambiguous,
        )

    houses: list[dict[str, Any]] | None = None
    if asc_sign is not None:
        houses = []
        for h in range(1, 13):
            sg = (asc_sign + h - 1) % 12
            houses.append(
                {
                    "house": h,
                    "sign": SIGNS[sg],
                    "lord": DOMICILE[sg],
                    "occupants": [name for name, cp in points.items() if cp.house == h],
                }
            )

    aspect_pool: dict[str, float] = {name: cp.lon for name, cp in points.items()}
    if angles is not None:
        aspect_pool["ASC"] = angles["ASC"].lon
        aspect_pool["MC"] = angles["MC"].lon

    names = list(aspect_pool)
    aspects: list[SynastryAspect] = []
    for i, pa in enumerate(names):
        for pb in names[i + 1 :]:
            if {pa, pb} == {"ASC", "MC"}:
                continue
            hit = _check_aspect(pa, aspect_pool[pa], pb, aspect_pool[pb], "modern")
            if hit is not None:
                aspects.append(hit)
    aspects.sort(key=lambda item: item.orb)

    return {
        "meta": {
            "a": _subject_meta(a),
            "b": _subject_meta(b),
            "midpoint_method": midpoint_method,
            "include_outer": include_outer,
            "unknown_time": unknown_time,
        },
        "points": points,
        "angles": angles,
        "houses": houses,
        "aspects": aspects,
    }


def _great_circle_midpoint(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float]:
    phi1, lam1 = math.radians(lat1), math.radians(lon1)
    phi2, lam2 = math.radians(lat2), math.radians(lon2)
    mx = 0.5 * (math.cos(phi1) * math.cos(lam1) + math.cos(phi2) * math.cos(lam2))
    my = 0.5 * (math.cos(phi1) * math.sin(lam1) + math.cos(phi2) * math.sin(lam2))
    mz = 0.5 * (math.sin(phi1) + math.sin(phi2))
    norm = math.sqrt(mx * mx + my * my + mz * mz)
    if norm < 1e-12:
        return 0.5 * (lat1 + lat2), 0.5 * (lon1 + lon2)
    mid_lat = math.degrees(math.atan2(mz, math.hypot(mx, my)))
    mid_lon = math.degrees(math.atan2(my, mx))
    return mid_lat, mid_lon


def davison(
    a: Subject,
    b: Subject,
    *,
    name: str = "Davison",
    settings: Settings | None = None,
) -> Subject:
    """Build a Davison time-and-space midpoint chart as a ``Subject`` in UTC."""
    jd_mid = 0.5 * (a.jd_ut + b.jd_ut)
    dt_mid = jd_ut_to_datetime(jd_mid)
    mid_lat, mid_lon = _great_circle_midpoint(a.lat, a.lon, b.lat, b.lon)
    sec = dt_mid.second + dt_mid.microsecond / 1e6
    eff_settings = settings if settings is not None else a.settings
    return Subject(
        dt_mid.year,
        dt_mid.month,
        dt_mid.day,
        dt_mid.hour,
        dt_mid.minute,
        sec,
        lat=mid_lat,
        lon=mid_lon,
        tz="UTC",
        name=name,
        settings=eff_settings,
    )


def _synastry_to_markdown(rel: dict[str, Any]) -> str:
    m = rel["meta"]
    na, nb = m["a"]["name"], m["b"]["name"]
    lines = [
        f"# Synastry: {na} × {nb}",
        f"- {na}: {m['a']['local_time']} ({m['a']['lat']:.2f}°, {m['a']['lon']:.2f}°)"
        + (" [unknown birth time]" if m["unknown_time_a"] else ""),
        f"- {nb}: {m['b']['local_time']} ({m['b']['lat']:.2f}°, {m['b']['lon']:.2f}°)"
        + (" [unknown birth time]" if m["unknown_time_b"] else ""),
        f"- Orbs: {m['orbs']}; outer planets={'yes' if m['include_outer'] else 'no'}; "
        f"angles={'yes' if m['include_angles'] else 'no'}; nodes={'yes' if m['include_nodes'] else 'no'}",
    ]

    sc = rel["sect_comparison"]
    lines.append("\n## Sect & Chart Rulers")
    lines.append(
        f"- {na}: sect={sc['a_sect'] or 'unknown'}, chart ruler={sc['a_chart_ruler'] or 'unknown'}"
    )
    lines.append(
        f"- {nb}: sect={sc['b_sect'] or 'unknown'}, chart ruler={sc['b_chart_ruler'] or 'unknown'}"
    )
    if sc["same_sect"] is not None:
        lines.append(f"- Same sect: {'yes' if sc['same_sect'] else 'no'}")

    lines.append("\n## Cross-Chart Aspects")
    if rel["aspects"]:
        for asp in rel["aspects"]:
            oos = " (out of sign)" if asp.out_of_sign else ""
            lines.append(f"- {na} {asp.a} {asp.kind} {nb} {asp.b}: {asp.orb}°{oos}")
    else:
        lines.append("- None within orb")

    ov = rel["house_overlays"]
    lines.append("\n## Directional House Overlays")
    for label, key in ((f"{na} in {nb}'s houses", "a_in_b"), (f"{nb} in {na}'s houses", "b_in_a")):
        lines.append(f"\n### {label}")
        block = ov[key]
        if block is None:
            lines.append("- Omitted (unknown birth time for receiving chart)")
            continue
        lines.append("| point | position | whole-sign house | quadrant house |")
        lines.append("|---|---|---|---|")
        for pt, item in block.items():
            qh = str(item.quadrant_house) if item.quadrant_house is not None else "-"
            lines.append(f"| {pt} | {item.degree}° {item.sign} | H{item.whole_sign_house} | {qh} |")

    lines.append("\n## Cross-Chart Receptions")
    if rel["receptions"]:
        for rec in rel["receptions"]:
            if rec["type"] == "mutual":
                asp_txt = f"in {rec['in_aspect']}" if rec["in_aspect"] else "in aversion"
                lines.append(
                    f"- MUTUAL {na} {rec['a_planet']} <-> {nb} {rec['b_planet']} "
                    f"({', '.join(rec['by'])}; {asp_txt})"
                )
            else:
                r_name = na if rec["receiver_chart"] == "a" else nb
                d_name = na if rec["received_chart"] == "a" else nb
                lines.append(
                    f"- {r_name} {rec['receiver']} receives {d_name} {rec['received']} "
                    f"({', '.join(rec['by'])}; via {rec['in_aspect']})"
                )
    else:
        lines.append("- None")
    return "\n".join(lines)


def _composite_to_markdown(rel: dict[str, Any]) -> str:
    m = rel["meta"]
    na, nb = m["a"]["name"], m["b"]["name"]
    lines = [
        f"# Composite: {na} × {nb}",
        f"- Midpoint method: {m['midpoint_method']}; outer planets={'yes' if m['include_outer'] else 'no'}"
        + ("; unknown birth time" if m["unknown_time"] else ""),
    ]

    lines.append("\n## Angles & Whole-Sign Houses")
    if rel["angles"] is None:
        lines.append("- Omitted (unknown birth time)")
    else:
        for k, cp in rel["angles"].items():
            amb = " [AMBIGUOUS 175-180°]" if cp.ambiguous else ""
            lines.append(f"- {k}: {cp.degree}° {cp.sign} (H{cp.house}, natal sep {cp.separation}°){amb}")

    lines.append("\n## Composite Points")
    lines.append("| point | position | house | natal sep | ambiguous |")
    lines.append("|---|---|---|---|---|")
    for name, cp in rel["points"].items():
        h_txt = f"H{cp.house}" if cp.house is not None else "-"
        amb_txt = "yes (175-180°)" if cp.ambiguous else ""
        lines.append(f"| {name} | {cp.degree}° {cp.sign} | {h_txt} | {cp.separation}° | {amb_txt} |")

    lines.append("\n## Internal Composite Aspects")
    if rel["aspects"]:
        for asp in rel["aspects"]:
            oos = " (out of sign)" if asp.out_of_sign else ""
            lines.append(f"- {asp.a} {asp.kind} {asp.b}: {asp.orb}°{oos}")
    else:
        lines.append("- None within orb")
    return "\n".join(lines)


def to_markdown(rel: dict[str, Any]) -> str:
    """Render a compact, LLM-ready Markdown summary for ``synastry()`` or ``composite()``."""
    if "house_overlays" in rel and "sect_comparison" in rel:
        return _synastry_to_markdown(rel)
    if "points" in rel and "meta" in rel and "midpoint_method" in rel["meta"]:
        return _composite_to_markdown(rel)
    raise ValueError("Unrecognized relationship dict; expected output of synastry() or composite()")


__all__ = [
    "CompositePoint",
    "HouseOverlay",
    "SynastryAspect",
    "composite",
    "davison",
    "synastry",
    "to_markdown",
]
