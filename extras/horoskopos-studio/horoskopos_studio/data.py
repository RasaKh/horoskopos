# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Chart data serialization for horoskopos-studio (Western, Traditional, Vedic, and Transits)."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from horoskopos import HOUSE_SYSTEMS, Subject
from horoskopos._core import ephemeris
from horoskopos.facts import star_contacts, time_lords as facts_time_lords
from horoskopos.subject import DEFAULT_OBJECTS
from horoskopos.timelords import firdaria
from horoskopos.traditional import (
    DOMICILE,
    OUTER,
    SIGNS,
    TRAD,
    Traditional,
    aspect_dict,
    sep,
    sign_of,
)
from horoskopos_core import apparent, lunar
from horoskopos_core.apparent import PERSPECTIVES, POSITION_MODES
from horoskopos_core.ayanamsa import AYANAMSA_NAMES
from horoskopos_core.time import julday, ut_to_tt
from horoskopos_core.vedic import calculate_birth_chart
from horoskopos_core.vedic.constants import ZODIAC_SIGNS

from .themes import THEMES

_ASPECT_ANGLES: tuple[tuple[str, int], ...] = (
    ("conjunction", 0),
    ("sextile", 60),
    ("square", 90),
    ("trine", 120),
    ("opposition", 180),
)

_KEYFRAME_BODIES: tuple[str, ...] = (
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
    "North Node",
    "Chiron",
)

_BODY_MAP: dict[str, str] = {
    "Sun": "sun",
    "Moon": "moon",
    "Mercury": "mercury",
    "Venus": "venus",
    "Mars": "mars",
    "Jupiter": "jupiter",
    "Saturn": "saturn",
    "Uranus": "uranus",
    "Neptune": "neptune",
    "Pluto": "pluto",
    "Chiron": "chiron",
}


def format_dms(lon: float) -> str:
    """Format an ecliptic longitude within its sign as ``DD°MM'SS\"``."""
    deg_in_sign = float(lon) % 30.0
    total_sec = min(int(round(deg_in_sign * 3600.0)), 30 * 3600 - 1)
    deg, rem = divmod(total_sec, 3600)
    minute, sec = divmod(rem, 60)
    return f"{deg:02d}°{minute:02d}'{sec:02d}\""


def _fmt_pos(lon: float) -> str:
    total_min = int(round((float(lon) % 360.0) * 60.0)) % (360 * 60)
    total_deg, minute = divmod(total_min, 60)
    sign_idx, deg = divmod(total_deg, 30)
    return f"{deg}°{minute:02d}' {SIGNS[sign_idx]}"


def _is_applying(la: float, va: float, lb: float, angle: float, vb: float = 0.0) -> bool:
    v_rel = va - vb
    if v_rel == 0.0:
        return False
    diff = (la - lb) % 360.0
    if angle == 0.0:
        if abs(diff - 180.0) < 1e-12:
            return True
        err = ((diff + 180.0) % 360.0) - 180.0
        return (err * v_rel) < 0.0
    if angle == 180.0:
        if diff == 0.0:
            return True
        err = diff - 180.0
        return (err * v_rel) < 0.0
    if diff == 0.0 or diff == 180.0:
        return True
    target = angle if diff < 180.0 else (360.0 - angle)
    err = diff - target
    return (err * v_rel) < 0.0


def _normalize_dt(value: datetime | str | None, default_tz: Any) -> datetime:
    if value is None:
        return datetime.now(default_tz)
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if value.tzinfo is None:
        return value.replace(tzinfo=default_tz)
    return value


def _subject_at(natal_subject: Subject, dt_val: datetime, *, label: str) -> Subject:
    tz_obj = ZoneInfo(natal_subject.tz)
    aware = _normalize_dt(dt_val, natal_subject.local.tzinfo or tz_obj)
    local_dt = aware.astimezone(tz_obj)
    sec = local_dt.second + local_dt.microsecond / 1e6
    safe_settings = replace(natal_subject.settings, house_system="W", polar_fallback=None)
    return Subject(
        local_dt.year,
        local_dt.month,
        local_dt.day,
        local_dt.hour,
        local_dt.minute,
        sec,
        lat=natal_subject.lat,
        lon=natal_subject.lon,
        tz=natal_subject.tz,
        name=f"{natal_subject.name} ({label})",
        settings=safe_settings,
    )


def transit_snapshot(
    natal_subject: Subject,
    transit_dt: datetime,
    *,
    include_outer: bool = True,
) -> dict[str, Any]:
    """Compute a transit snapshot against ``natal_subject`` at ``transit_dt``."""
    transit_sub = _subject_at(natal_subject, transit_dt, label="transit")
    t_pos = transit_sub.positions()
    n_pos = natal_subject.positions()
    n_angles = natal_subject.angles()

    outer_set = set(OUTER)
    allowed_names = [
        name
        for name in DEFAULT_OBJECTS
        if name in t_pos and (include_outer or name not in outer_set)
    ]

    positions: dict[str, dict[str, Any]] = {}
    for name in allowed_names:
        pos = t_pos[name]
        positions[name] = {
            "lon": round(pos.lon, 4),
            "lat": round(pos.lat, 4),
            "distance": round(pos.distance, 6),
            "speed": round(pos.speed, 4),
            "ra": round(pos.ra, 4),
            "dec": round(pos.dec, 4),
            "sign": pos.sign,
            "degree": round(pos.degree, 4),
            "dms": format_dms(pos.lon),
            "retrograde": bool(pos.retrograde),
            "natal_house": natal_subject.house_of(pos.lon),
        }

    aspect_transit_names = [
        name
        for name in TRAD + (OUTER if include_outer else ()) + ("North Node", "Chiron")
        if name in t_pos
    ]
    natal_targets: dict[str, float] = {
        name: n_pos[name].lon
        for name in TRAD + (OUTER if include_outer else ()) + ("North Node", "Chiron")
        if name in n_pos
    }
    natal_targets["ASC"] = n_angles["ASC"]
    natal_targets["MC"] = n_angles["MC"]

    aspects: list[dict[str, Any]] = []
    for t_name in aspect_transit_names:
        t_obj = t_pos[t_name]
        lon_t = t_obj.lon
        spd_t = t_obj.speed
        for n_name, lon_n in natal_targets.items():
            dist = sep(lon_t, lon_n)
            max_orb = 4.0 if (t_name in ("Sun", "Moon") or n_name in ("Sun", "Moon", "ASC", "MC")) else 3.0
            for aspect_name, angle in _ASPECT_ANGLES:
                orb = abs(dist - angle)
                if orb <= max_orb:
                    aspects.append(
                        {
                            "transit": t_name,
                            "natal": n_name,
                            "aspect": aspect_name,
                            "angle": angle,
                            "orb": round(orb, 2),
                            "applying": _is_applying(lon_t, spd_t, lon_n, float(angle)),
                            "transit_lon": round(lon_t, 4),
                            "natal_lon": round(lon_n, 4),
                        }
                    )

    aspects.sort(key=lambda item: item["orb"])
    return {
        "iso": transit_sub.local.isoformat(),
        "utc": transit_sub.utc.isoformat(),
        "epoch_ms": int(round(transit_sub.utc.timestamp() * 1000)),
        "positions": positions,
        "aspects": aspects,
    }


def _compute_keyframes_series(
    natal_subject: Subject,
    center_utc: datetime,
    offsets_hours: list[int],
) -> list[dict[str, Any]]:
    st = natal_subject.settings
    eph = ephemeris()
    ayan = st.ayanamsa if st.zodiac == "sidereal" else None
    obs = (natal_subject.lat, natal_subject.lon, st.altitude_m) if st.perspective == "topocentric" else None
    natal_tz = ZoneInfo(natal_subject.tz)

    dts_utc = [center_utc + timedelta(hours=h) for h in offsets_hours]
    jd_uts = [
        julday(
            u.year,
            u.month,
            u.day,
            u.hour + u.minute / 60.0 + (u.second + u.microsecond / 1e6) / 3600.0,
        )
        for u in dts_utc
    ]
    jd_tts = [float(ut_to_tt(jd)) for jd in jd_uts]

    bodies = [
        b
        for b in _KEYFRAME_BODIES
        if not (st.perspective == "heliocentric" and b in ("Sun", "North Node"))
    ]

    series: dict[str, tuple[list[float], list[float]]] = {}
    for body in bodies:
        if body == "North Node":
            pt = (
                lunar.true_node(eph, jd_tts, precession=st.precession, ayanamsa=ayan)
                if st.node == "true"
                else lunar.mean_node(jd_tts, precession=st.precession, ayanamsa=ayan, eph=eph)
            )
            lons = [round(float(x), 4) for x in pt.lon]
            spds = [round(float(x), 4) for x in pt.speed]
        else:
            key = _BODY_MAP[body]
            app = apparent.apparent(
                eph,
                key,
                jd_tts,
                precession=st.precession,
                perspective=st.perspective,
                observer=obs,
                ut1=jd_uts,
                mode=st.position,
                ayanamsa=ayan,
            )
            spd = apparent.longitude_speed(
                eph,
                key,
                jd_tts,
                precession=st.precession,
                perspective=st.perspective,
                observer=obs,
                ut1=jd_uts,
                mode=st.position,
                ayanamsa=ayan,
            )
            lons = [round(float(x), 4) for x in app.lon]
            spds = [round(float(x), 4) for x in spd]
        series[body] = (lons, spds)

    frames: list[dict[str, Any]] = []
    for idx, dt_utc in enumerate(dts_utc):
        planets = {
            body: {"lon": series[body][0][idx], "speed": series[body][1][idx]}
            for body in bodies
        }
        frames.append(
            {
                "iso": dt_utc.astimezone(natal_tz).isoformat(),
                "epoch_ms": int(round(dt_utc.timestamp() * 1000)),
                "planets": planets,
            }
        )
    return frames


def transit_keyframes(
    natal_subject: Subject,
    center_dt: datetime,
    span_days: int = 180,
    step_days: int = 3,
) -> dict[str, list[dict[str, Any]]]:
    """Emit daily (±180d, step 3d) and hourly (±7d, step 6h) transit keyframes."""
    aware = _normalize_dt(center_dt, natal_subject.local.tzinfo or ZoneInfo(natal_subject.tz))
    center_utc = aware.astimezone(timezone.utc)

    daily_offsets = [d * 24 for d in range(-span_days, span_days + 1, step_days)]
    hourly_offsets = list(range(-7 * 24, 7 * 24 + 1, 6))

    return {
        "daily": _compute_keyframes_series(natal_subject, center_utc, daily_offsets),
        "hourly": _compute_keyframes_series(natal_subject, center_utc, hourly_offsets),
    }


def _serialize_traditional(
    subject: Subject,
    ref_dt: datetime,
    *,
    include_stars: bool,
) -> dict[str, Any]:
    t = Traditional(subject, include_outer=False)
    t_modern = Traditional(subject, include_outer=True)

    lots = {
        name: {
            "lon": round(lon, 4),
            "sign": SIGNS[sign_of(lon)],
            "degree": round(lon % 30.0, 2),
            "pos": _fmt_pos(lon),
            "house": t.house(lon),
            "lord": DOMICILE[sign_of(lon)],
        }
        for name, lon in t.lots().items()
    }

    tl = facts_time_lords(subject, ref_dt)
    ref_utc = ref_dt.astimezone(timezone.utc)
    horizon_end = max(subject.utc + timedelta(days=100.0 * 365.2425), ref_utc + timedelta(days=1))
    majors = [
        {
            "ruler": per.ruler,
            "start": per.start.date().isoformat(),
            "end": per.end.date().isoformat(),
            "years": round((per.end - per.start).total_seconds() / (86400.0 * 365.2425), 1),
            "active": per.start <= ref_utc < per.end,
        }
        for per in firdaria(subject.utc, t.is_day, end_dt=horizon_end)
        if per.level == 1
    ]
    tl["firdaria"]["majors"] = majors

    return {
        "sect": t.sect(),
        "dignities": t.dignities(),
        "solar_phase": t.solar_phase(),
        "receptions": t.receptions(),
        "testimonies": t.testimonies(),
        "lots": lots,
        "house_rulers": t.house_rulers(),
        "dispositors": t.dispositors(),
        "aspects_sign": [aspect_dict(a) for a in t.aspects("sign", include_outer=False)],
        "aspects_degree_moiety": [
            aspect_dict(a) for a in t.aspects("degree", "moiety", include_outer=False)
        ],
        "aspects_degree_modern": [
            aspect_dict(a) for a in t_modern.aspects("degree", "modern", include_outer=True)
        ],
        "aversions": [list(item) for item in t.aversions()],
        "time_lords": tl,
        "fixed_stars": star_contacts(subject) if include_stars else [],
    }


def _serialize_vedic(subject: Subject, ref_dt: datetime) -> dict[str, Any]:
    as_of_local = ref_dt.astimezone(subject.local.tzinfo)
    as_of_naive = as_of_local.replace(tzinfo=None)
    chart = calculate_birth_chart(
        ephemeris(),
        birth_date=subject.local,
        latitude=subject.lat,
        longitude=subject.lon,
        name=subject.name,
        dasha_depth=3,
        dasha_as_of=as_of_local,
    )

    h1 = chart.d1_chart.houses[0]
    d1_planets = []
    for p in chart.d1_chart.planets:
        lon = ZODIAC_SIGNS.index(p.sign) * 30.0 + p.sign_degrees
        d1_planets.append(
            {
                "body": p.celestial_body,
                "sign": p.sign,
                "sign_degrees": round(p.sign_degrees, 4),
                "dms": format_dms(p.sign_degrees),
                "lon": round(lon, 4),
                "nakshatra": p.nakshatra,
                "pada": p.pada,
                "nakshatra_deity": p.nakshatra_deity,
                "house": p.house,
                "motion_type": p.motion_type,
                "retrograde": p.motion_type == "retrograde",
                "dignity": p.dignities.dignity,
                "shadbala": p._format_shadbala(),
                "conjuncts": list(p.conjuncts),
                "has_lordship_houses": list(p.has_lordship_houses),
                "aspects": p.aspects,
            }
        )

    d1_houses = [
        {
            "number": h.number,
            "sign": h.sign,
            "lord": h.lord,
            "lord_placed_sign": h.lord_placed_sign,
            "lord_placed_house": h.lord_placed_house,
            "bhava_bala": round(h.bhava_bala, 2),
            "occupants": [occ.celestial_body for occ in h.occupants],
            "purposes": list(h.purposes),
        }
        for h in chart.d1_chart.houses
    ]

    d9_raw = chart.divisional_charts["d9"]
    d9_houses = [
        {
            "number": h.number,
            "sign": h.sign,
            "lord": h.lord,
            "d1_house_placement": h.d1_house_placement,
            "occupants": [
                {
                    "body": occ.celestial_body,
                    "sign": occ.sign,
                    "d1_house_placement": occ.d1_house_placement,
                }
                for occ in h.occupants
            ],
        }
        for h in d9_raw.houses
    ]
    d9_planets = [
        {
            "body": occ.celestial_body,
            "sign": occ.sign,
            "house": h.number,
            "d1_house_placement": occ.d1_house_placement,
        }
        for h in d9_raw.houses
        for occ in h.occupants
    ]

    dashas_dict = chart.dashas.to_dict()
    mahadashas: list[dict[str, Any]] = []
    for md_lord, md_data in chart.dashas.all.get("mahadashas", {}).items():
        antardashas: list[dict[str, Any]] = []
        for ad_lord, ad_data in md_data.get("antardashas", {}).items():
            pratyantardashas = [
                {
                    "lord": pd_lord,
                    "start": pd_data["start"].date().isoformat(),
                    "end": pd_data["end"].date().isoformat(),
                    "active": pd_data["start"] <= as_of_naive < pd_data["end"],
                }
                for pd_lord, pd_data in ad_data.get("pratyantardashas", {}).items()
            ]
            antardashas.append(
                {
                    "lord": ad_lord,
                    "start": ad_data["start"].date().isoformat(),
                    "end": ad_data["end"].date().isoformat(),
                    "active": ad_data["start"] <= as_of_naive < ad_data["end"],
                    "pratyantardashas": pratyantardashas,
                }
            )
        mahadashas.append(
            {
                "lord": md_lord,
                "start": md_data["start"].date().isoformat(),
                "end": md_data["end"].date().isoformat(),
                "active": md_data["start"] <= as_of_naive < md_data["end"],
                "antardashas": antardashas,
            }
        )

    return {
        "ayanamsa": {
            "name": chart.ayanamsa.name,
            "value": round(chart.ayanamsa.value, 6),
        },
        "panchanga": {
            "tithi": chart.panchanga.tithi,
            "nakshatra": chart.panchanga.nakshatra,
            "yoga": chart.panchanga.yoga,
            "karana": chart.panchanga.karana,
            "vaara": chart.panchanga.vaara,
        },
        "d1": {
            "ascendant": {
                "sign": h1.sign,
                "sign_degrees": round(h1.sign_degrees or 0.0, 4),
                "dms": format_dms(h1.sign_degrees or 0.0),
                "nakshatra": h1.nakshatra,
                "pada": h1.pada,
                "nakshatra_deity": h1.nakshatra_deity,
            },
            "planets": d1_planets,
            "houses": d1_houses,
        },
        "d9": {
            "ascendant": {
                "sign": d9_raw.ascendant.sign,
                "d1_house_placement": d9_raw.ascendant.d1_house_placement,
            },
            "planets": d9_planets,
            "houses": d9_houses,
        },
        "ashtakavarga": {
            "sav": dict(chart.ashtakavarga.sav),
            "bhav": {k: dict(v) for k, v in chart.ashtakavarga.bhav.items()},
        },
        "dashas": {
            "as_of": as_of_local.isoformat(),
            "balance": dict(chart.dashas.balance),
            "current": dashas_dict["current"],
            "upcoming": dashas_dict["upcoming"],
            "mahadashas": mahadashas,
        },
    }


def chart_payload(
    subject: Subject,
    *,
    transit_dt: datetime | None = None,
    when: datetime | None = None,
    include_vedic: bool = True,
    include_keyframes: bool = True,
    include_stars: bool = True,
) -> dict[str, Any]:
    """Build the complete JSON-serializable studio payload for ``subject``."""
    st = subject.settings
    natal_tz = subject.local.tzinfo or ZoneInfo(subject.tz)
    ref_dt = _normalize_dt(when if when is not None else transit_dt, natal_tz)
    t_dt = _normalize_dt(transit_dt if transit_dt is not None else ref_dt, natal_tz)

    cusps = subject.houses()
    angles_raw = subject.angles()
    pos_raw = subject.positions()
    asc_sign_idx = sign_of(angles_raw["ASC"])

    positions = {
        name: {
            "lon": round(pos.lon, 4),
            "lat": round(pos.lat, 4),
            "distance": round(pos.distance, 6),
            "speed": round(pos.speed, 4),
            "ra": round(pos.ra, 4),
            "dec": round(pos.dec, 4),
            "sign": pos.sign,
            "degree": round(pos.degree, 4),
            "dms": format_dms(pos.lon),
            "retrograde": bool(pos.retrograde),
            "house_quadrant": subject.house_of(pos.lon),
            "house_whole_sign": ((sign_of(pos.lon) - asc_sign_idx) % 12) + 1,
        }
        for name, pos in pos_raw.items()
    }

    angles = {
        key: {
            "lon": round(val, 4),
            "sign": SIGNS[sign_of(val)],
            "degree": round(val % 30.0, 4),
            "dms": format_dms(val),
            "house_whole_sign": ((sign_of(val) - asc_sign_idx) % 12) + 1,
        }
        for key, val in angles_raw.items()
    }

    system_used = subject.effective_house_system
    houses = {
        "cusps": [round(c, 4) for c in cusps],
        "count": len(cusps),
        "reversed": bool(subject.houses_reversed()),
        "system_used": system_used,
        "system_name": HOUSE_SYSTEMS.get(system_used, system_used),
        "is_gauquelin": len(cusps) == 36,
    }

    meta = {
        "name": subject.name,
        "local_time": subject.local.isoformat(),
        "utc": subject.utc.isoformat(),
        "lat": subject.lat,
        "lon": subject.lon,
        "tz": subject.tz,
        "jd_ut": round(subject.jd_ut, 6),
        "jd_tt": round(subject.jd_tt, 6),
        "settings": {
            "house_system": st.house_system,
            "effective_house_system": system_used,
            "zodiac": st.zodiac,
            "ayanamsa": st.ayanamsa if st.zodiac == "sidereal" else None,
            "perspective": st.perspective,
            "position": st.position,
            "node": st.node,
            "lilith": st.lilith,
            "altitude_m": st.altitude_m,
            "polar_fallback": st.polar_fallback,
            "precession": st.precession,
        },
    }

    is_heliocentric = st.perspective == "heliocentric"
    traditional_data = (
        None if is_heliocentric else _serialize_traditional(subject, ref_dt, include_stars=include_stars)
    )
    vedic_data = (
        None if (not include_vedic or is_heliocentric) else _serialize_vedic(subject, ref_dt)
    )

    transit_data = transit_snapshot(subject, t_dt)
    if include_keyframes:
        transit_data["keyframes"] = transit_keyframes(subject, t_dt)

    options = {
        "house_systems": dict(HOUSE_SYSTEMS),
        "ayanamsas": list(AYANAMSA_NAMES),
        "zodiacs": ["tropical", "sidereal"],
        "perspectives": list(PERSPECTIVES),
        "position_modes": list(POSITION_MODES),
        "node_modes": ["true", "mean"],
        "lilith_modes": ["mean", "true", "interpolated"],
        "themes": list(THEMES.keys()),
    }

    return {
        "meta": meta,
        "positions": positions,
        "angles": angles,
        "houses": houses,
        "traditional": traditional_data,
        "vedic": vedic_data,
        "transit": transit_data,
        "options": options,
    }


__all__ = [
    "format_dms",
    "transit_snapshot",
    "transit_keyframes",
    "chart_payload",
]
