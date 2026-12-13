# SPDX-License-Identifier: MIT
# Derived from northtara/jyotishganit (https://github.com/northtara/jyotishganit)
# Copyright (c) 2024 NorthTara Research
# Adapted for horoskopos-core (.heph / ERFA backend).
"""Astronomical backend for built-in Vedic astrology, powered by horoskopos-core
(.heph JPL DE441 ephemeris + ERFA). Zero Skyfield, zero pandas, zero downloads.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
import threading
import warnings

import erfa
import numpy as np

from .. import apparent as _app
from ..ephem import Ephemeris
from .constants import (
    NAKSHATRA_DEITIES,
    NAKSHATRAS,
    PLANETARY_DIGNITIES,
    PLANETARY_TATTVA,
    SIGN_TATTVA,
    TATTVA_RELATIONS,
    ZODIAC_SIGNS,
)
from .models import Ayanamsa as AyanamsaModel
from .models import Person, PlanetDignities, PlanetPosition

DJM0 = _app.DJM0
_SUNRISE_ALT_DEG = -50.0 / 60.0  # -0.833333 deg (USNO solar radius + refraction)
_EARTH_RADIUS_KM = 6378.137

_BODY_MAP = {
    "Sun": "sun",
    "Moon": "moon",
    "Mars": "mars",
    "Mercury": "mercury",
    "Jupiter": "jupiter",
    "Venus": "venus",
    "Saturn": "saturn",
}

_DEFAULT_EPH_LOCK = threading.Lock()
_DEFAULT_EPH: Ephemeris | None = None


def set_default_ephemeris(eph: Ephemeris | None) -> None:
    """Register (or clear with None) a process-wide default `Ephemeris` for
    Vedic helper calls when `eph` is omitted."""
    global _DEFAULT_EPH
    with _DEFAULT_EPH_LOCK:
        _DEFAULT_EPH = eph


def get_default_ephemeris() -> Ephemeris | None:
    with _DEFAULT_EPH_LOCK:
        return _DEFAULT_EPH


def _resolve_eph(eph: Ephemeris | None) -> Ephemeris:
    if eph is not None:
        return eph
    default = get_default_ephemeris()
    if default is not None:
        return default
    raise ValueError(
        "an Ephemeris instance is required (pass eph=... or call vedic.set_default_ephemeris(eph))"
    )


@dataclass(frozen=True)
class TimePoint:
    """Instant represented in UTC, Terrestrial Time (TT JD), and UT1 JD."""

    utc: datetime
    tt: float
    ut1: float


def delta_t_seconds(year: float) -> float:
    """Approximate Delta-T = TT - UT1 in seconds (Espenak & Meeus, NASA).
    Used outside the ERFA UTC leap-second table (pre-1961 and far future)."""
    y = float(year)
    if y < -500.0:
        u = (y - 1820.0) / 100.0
        return -20.0 + 32.0 * u * u
    if y < 500.0:
        u = y / 100.0
        return (
            10583.6
            - 1014.41 * u
            + 33.78311 * u**2
            - 5.952053 * u**3
            - 0.1798452 * u**4
            + 0.022174192 * u**5
            + 0.0090316521 * u**6
        )
    if y < 1600.0:
        u = (y - 1000.0) / 100.0
        return (
            1574.2
            - 556.01 * u
            + 71.23472 * u**2
            + 0.319781 * u**3
            - 0.8503463 * u**4
            - 0.005050998 * u**5
            + 0.0083572073 * u**6
        )
    if y < 1700.0:
        t = y - 1600.0
        return 120.0 - 0.9808 * t - 0.01532 * t**2 + t**3 / 7129.0
    if y < 1800.0:
        t = y - 1700.0
        return 8.83 + 0.1603 * t - 0.0059285 * t**2 + 0.00013336 * t**3 - t**4 / 1174000.0
    if y < 1860.0:
        t = y - 1800.0
        return (
            13.72
            - 0.332447 * t
            + 0.0068612 * t**2
            + 0.0041116 * t**3
            - 0.00037436 * t**4
            + 0.0000121272 * t**5
            - 0.0000001699 * t**6
            + 0.000000000875 * t**7
        )
    if y < 1900.0:
        t = y - 1860.0
        return (
            7.62
            + 0.5737 * t
            - 0.251754 * t**2
            + 0.01680668 * t**3
            - 0.0004473624 * t**4
            + t**5 / 233174.0
        )
    if y < 1920.0:
        t = y - 1900.0
        return -2.79 + 1.494119 * t - 0.0598939 * t**2 + 0.0061966 * t**3 - 0.000197 * t**4
    if y < 1941.0:
        t = y - 1920.0
        return 21.20 + 0.84493 * t - 0.076100 * t**2 + 0.0020936 * t**3
    if y < 1961.0:
        t = y - 1950.0
        return 29.07 + 0.407 * t - t**2 / 233.0 + t**3 / 2547.0
    if y < 1986.0:
        t = y - 1975.0
        return 45.45 + 1.067 * t - t**2 / 260.0 - t**3 / 718.0
    if y < 2005.0:
        t = y - 2000.0
        return (
            63.86
            + 0.3345 * t
            - 0.060374 * t**2
            + 0.0017275 * t**3
            + 0.000651814 * t**4
            + 0.00002373599 * t**5
        )
    if y < 2050.0:
        t = y - 2000.0
        return 62.92 + 0.32217 * t + 0.005589 * t**2
    if y < 2150.0:
        return -20.0 + 32.0 * ((y - 1820.0) / 100.0) ** 2 - 0.5628 * (2150.0 - y)
    u = (y - 1820.0) / 100.0
    return -20.0 + 32.0 * u * u


def _utc_to_jd_ut(utc_dt: datetime) -> float:
    d1, d2 = erfa.cal2jd(utc_dt.year, utc_dt.month, utc_dt.day)
    dayfrac = (
        utc_dt.hour * 3600.0
        + utc_dt.minute * 60.0
        + utc_dt.second
        + utc_dt.microsecond / 1e6
    ) / 86400.0
    return float(d1 + d2 + dayfrac)


def _jd_ut_to_utc_datetime(jd_ut: float) -> datetime:
    iy, im, id_, fd = erfa.jd2cal(DJM0, float(jd_ut) - DJM0)
    return datetime(int(iy), int(im), int(id_)) + timedelta(days=float(fd))


def _normalize_local_and_offset(
    birth_date: datetime, timezone_offset: float | None
) -> tuple[datetime, float]:
    """Normalize an aware or naive local datetime to `(naive_local, offset_hours)`.
    Raises ValueError if an aware datetime disagrees with an explicit offset."""
    tz_off = birth_date.utcoffset()
    local = birth_date.replace(tzinfo=None)
    if tz_off is not None:
        derived = tz_off.total_seconds() / 3600.0
        if timezone_offset is not None and not math.isclose(
            float(timezone_offset), derived, abs_tol=1e-6
        ):
            raise ValueError(
                f"timezone_offset ({timezone_offset}) disagrees with birth_date tzinfo ({derived})"
            )
        return local, derived
    return local, 0.0 if timezone_offset is None else float(timezone_offset)


def time_from_utc(utc_dt: datetime, *, delta_t: float | None = None) -> TimePoint:
    """Construct a `TimePoint` from a naive UTC `datetime`."""
    utc_naive = utc_dt.replace(tzinfo=None)
    jd_ut = _utc_to_jd_ut(utc_naive)
    if delta_t is not None:
        return TimePoint(utc=utc_naive, tt=jd_ut + float(delta_t) / 86400.0, ut1=jd_ut)
    if 1961 <= utc_naive.year <= 2035:
        try:
            sec = utc_naive.second + utc_naive.microsecond / 1e6
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", erfa.ErfaWarning)
                u1, u2 = erfa.dtf2d(
                    "UTC",
                    utc_naive.year,
                    utc_naive.month,
                    utc_naive.day,
                    utc_naive.hour,
                    utc_naive.minute,
                    sec,
                )
                tai1, tai2 = erfa.utctai(u1, u2)
                t1, t2 = erfa.taitt(tai1, tai2)
            return TimePoint(utc=utc_naive, tt=float(t1 + t2), ut1=jd_ut)
        except erfa.ErfaError:
            pass
    year_f = utc_naive.year + (utc_naive.month - 0.5) / 12.0
    dt = delta_t_seconds(year_f)
    return TimePoint(utc=utc_naive, tt=jd_ut + dt / 86400.0, ut1=jd_ut)


def time_from_datetime(
    birth_date: datetime,
    timezone_offset: float | None = None,
    *,
    delta_t: float | None = None,
) -> TimePoint:
    """Create a `TimePoint` from a local birth `datetime` and UTC offset (hours)."""
    local, offset = _normalize_local_and_offset(birth_date, timezone_offset)
    utc_dt = local - timedelta(hours=offset)
    return time_from_utc(utc_dt, delta_t=delta_t)


def _as_tt(t: TimePoint | float) -> float:
    return float(t.tt) if hasattr(t, "tt") else float(t)


def _as_ut1(t: TimePoint | float) -> float:
    return float(t.ut1) if hasattr(t, "ut1") else float(t)


def calculate_ayanamsa(
    t: TimePoint | float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Anchor apparent Spica (HIP 65474) at 180 deg in the true ecliptic/equinox of date."""
    e = _resolve_eph(eph)
    return float(
        _app.spica_ayanamsa(e, _as_tt(t), precession=precession, nutation=nutation)
    )


def tropical_to_sidereal(tropical_lon: float, ayanamsa: float) -> float:
    """Convert tropical longitude to sidereal longitude in [0, 360)."""
    return (tropical_lon - ayanamsa) % 360.0


def calculate_obliquity(t: TimePoint | float) -> float:
    """Mean obliquity of the ecliptic using the IAU 1980 formula (degrees)."""
    T = (_as_tt(t) - 2451545.0) / 36525.0
    eps_arcsec = 84381.448 - 46.8150 * T - 0.00059 * T**2 + 0.001813 * T**3
    return eps_arcsec / 3600.0


def calculate_true_obliquity(
    t: TimePoint | float,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """True obliquity of date (degrees), matching `apparent.npb_matrix()`."""
    _, eps = _app.npb_matrix(_as_tt(t), precession=precession, nutation=nutation)
    return float(np.degrees(eps[0]))


_GL_NODES, _GL_WEIGHTS = np.polynomial.legendre.leggauss(32)


def _vondrak_cio_locator(tt: np.ndarray) -> np.ndarray:
    """Long-term CIO locator s (radians) integrated directly along Vondrak's
    equator pole trajectory: ds/dt = -(X dY/dt - Y dX/dt) / (1 + Z).
    Avoids IAU 2006's T^5 polynomial divergence over multi-millennia spans."""
    epj_end = erfa.epj(DJM0, tt - DJM0)
    out = np.empty(tt.shape, dtype=float)
    h_yr = 0.01  # 3.65-day centred finite difference for smooth secular pole
    for idx, ep1 in enumerate(epj_end):
        half = 0.5 * (ep1 - 2000.0)
        if abs(half) < 1e-12:
            out[idx] = 0.0
            continue
        mid = 0.5 * (ep1 + 2000.0)
        u = mid + half * _GL_NODES
        p = erfa.ltpequ(u)
        dp = (erfa.ltpequ(u + h_yr) - erfa.ltpequ(u - h_yr)) / (2.0 * h_yr)
        integrand = -(p[:, 0] * dp[:, 1] - p[:, 1] * dp[:, 0]) / (1.0 + p[:, 2])
        out[idx] = float(half * np.dot(_GL_WEIGHTS, integrand))
    return out


def _gast_rad(
    tt: np.ndarray,
    ut1: np.ndarray,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> np.ndarray:
    """Greenwich Apparent Sidereal Time (radians) consistent with `npb_matrix`.
    Uses IAU 2006 `erfa.gst06` within +-2000 years of J2000 and switches to
    Vondrak pole-integrated CIO locator `s` + `erfa.era00`/`erfa.eors` on
    multi-millennia dates so long-term DE441 epochs never suffer T^5 blowup."""
    tt = np.atleast_1d(np.asarray(tt, dtype=float))
    ut1 = np.atleast_1d(np.asarray(ut1, dtype=float))
    R, _ = _app.npb_matrix(tt, precession=precession, nutation=nutation)
    if precession != "iau2006" and np.any(np.abs(tt - 2451545.0) > 20.0 * 36525.0):
        s = _vondrak_cio_locator(tt)
        era = np.asarray(erfa.era00(DJM0, ut1 - DJM0), dtype=float)
        eo = np.asarray(erfa.eors(R, s), dtype=float)
        return (era - eo) % (2.0 * np.pi)
    return np.asarray(
        erfa.gst06(DJM0, ut1 - DJM0, DJM0, tt - DJM0, R), dtype=float
    )


def calculate_ascendant(
    t: TimePoint,
    latitude: float,
    longitude: float,
    ayanamsa: float,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Calculate the eastern horizon's intersection with the true ecliptic of date."""
    gast = float(_gast_rad(t.tt, t.ut1, precession=precession, nutation=nutation)[0])
    lst_rad = gast + math.radians(longitude)
    obl_rad = math.radians(
        calculate_true_obliquity(t, precession=precession, nutation=nutation)
    )
    lat_rad = math.radians(latitude)

    y = -math.cos(lst_rad)
    x = math.sin(lst_rad) * math.cos(obl_rad) + math.tan(lat_rad) * math.sin(obl_rad)
    asc_tropical = (math.degrees(math.atan2(y, x)) + 180.0) % 360.0
    return tropical_to_sidereal(asc_tropical, ayanamsa)


def calculate_mean_node_longitude(
    t: TimePoint | float,
    *,
    nutation: str = "2000a",
) -> float:
    """Approximate mean ascending lunar node in the true equinox of date (degrees)."""
    tt = _as_tt(t)
    T = (tt - 2451545.0) / 36525.0
    if nutation == "2000a":
        dpsi, _ = erfa.nut06a(DJM0, tt - DJM0)
    elif nutation == "2000b":
        dpsi, _ = erfa.nut00b(DJM0, tt - DJM0)
    else:
        raise ValueError(f"nutation must be '2000a' or '2000b', not {nutation!r}")
    return (125.04452 - 1934.136261 * T + math.degrees(float(dpsi))) % 360.0


def get_planet_velocity(
    planet_name: str,
    t: TimePoint | float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Apparent geocentric ecliptic longitude rate in degrees/day."""
    if planet_name in ("Rahu", "Ketu"):
        return -0.05295376  # Mean lunar node retrograde rate (deg/day)
    body = _BODY_MAP.get(planet_name)
    if body is None:
        return 0.0
    e = _resolve_eph(eph)
    return float(
        _app.longitude_speed(
            e, body, _as_tt(t), precession=precession, nutation=nutation
        )
    )


def get_motion_type(
    planet_name: str,
    t: TimePoint | float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> str:
    """Return 'direct', 'retrograde', or 'stationary' for a Vedic graha."""
    if planet_name in ("Sun", "Moon"):
        return "direct"
    if planet_name in ("Rahu", "Ketu"):
        return "retrograde"
    if planet_name not in _BODY_MAP:
        return "direct"
    rate = get_planet_velocity(
        planet_name, t, eph=eph, precession=precession, nutation=nutation
    )
    if abs(rate) <= 1e-3:
        return "stationary"
    return "retrograde" if rate < 0.0 else "direct"


def get_planet_declination(
    planet_name: str,
    t: TimePoint | float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Apparent declination relative to the true equator/equinox of date (degrees)."""
    if planet_name in ("Rahu", "Ketu"):
        return 0.0
    body = _BODY_MAP.get(planet_name)
    if body is None:
        return 0.0
    e = _resolve_eph(eph)
    pos = _app.apparent(e, body, _as_tt(t), precession=precession, nutation=nutation)
    return float(pos.dec)


def get_planet_longitude(
    planet_name: str,
    t: TimePoint | float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Apparent tropical ecliptic longitude of date (degrees)."""
    if planet_name == "Rahu":
        return calculate_mean_node_longitude(t, nutation=nutation)
    if planet_name == "Ketu":
        return (calculate_mean_node_longitude(t, nutation=nutation) + 180.0) % 360.0
    body = _BODY_MAP.get(planet_name)
    if body is None:
        raise ValueError(f"unknown Vedic body {planet_name!r}")
    e = _resolve_eph(eph)
    pos = _app.apparent(e, body, _as_tt(t), precession=precession, nutation=nutation)
    return float(pos.lon)


def get_planet_tattva(planet: str) -> str:
    return PLANETARY_TATTVA.get(planet, "Water")


def get_sign_tattva(sign: str) -> str:
    return SIGN_TATTVA.get(sign, "Water")


def get_friendly_tattvas(tattva: str) -> list[str]:
    return TATTVA_RELATIONS.get(tattva, [])


def calculate_dignities(planet: str, sign: str, degrees: float) -> PlanetDignities:
    """Calculate dignities for a planet in given sign at given degrees using priorities."""
    planet_data = PLANETARY_DIGNITIES.get(planet, {})
    planet_tattva = planet_data.get("element", "Water")
    rashi_tattva = SIGN_TATTVA.get(sign, "Water")
    friendly_tattvas = TATTVA_RELATIONS.get(planet_tattva, [])

    if (
        planet_data.get("exaltation")
        and sign == planet_data["exaltation"]["sign"]
        and planet_data["exaltation"]["degrees"] is not None
        and abs(degrees - planet_data["exaltation"]["degrees"]) < 0.05
    ):
        dignity = "deep_exaltation"
    elif (
        planet_data.get("debilitation")
        and sign == planet_data["debilitation"]["sign"]
        and planet_data["debilitation"]["degrees"] is not None
        and abs(degrees - planet_data["debilitation"]["degrees"]) < 0.05
    ):
        dignity = "deep_debilitation"
    elif planet_data.get("exaltation") and sign == planet_data["exaltation"]["sign"]:
        dignity = "exalted"
    elif (
        planet_data.get("debilitation") and sign == planet_data["debilitation"]["sign"]
    ):
        dignity = "debilitated"
    elif (
        planet_data.get("moolatrikona")
        and sign == planet_data["moolatrikona"]["sign"]
        and planet_data["moolatrikona"]["min_degrees"]
        <= degrees
        <= planet_data["moolatrikona"]["max_degrees"]
    ):
        dignity = "moolatrikona"
    elif sign in planet_data.get("own_signs", []):
        dignity = "own_sign"
    else:
        dignity = "neutral"

    return PlanetDignities(
        dignity=dignity,
        planet_tattva=planet_tattva,
        rashi_tattva=rashi_tattva,
        friendly_tattvas=friendly_tattvas,
    )


def lon_to_sign_degrees(longitude: float) -> tuple[str, float]:
    """Convert ecliptic longitude to sign and degrees within sign."""
    lon = longitude % 360.0
    sign_index = int(lon // 30.0) % 12
    return ZODIAC_SIGNS[sign_index], lon % 30.0


def lon_to_nakshatra(longitude: float) -> tuple[str, int, str]:
    """Convert longitude to (nakshatra, pada, deity)."""
    lon = longitude % 360.0
    span = 360.0 / 27.0
    pada_span = span / 4.0
    index = int(lon / span) % 27
    remainder = lon % span
    pada = min(4, int(remainder / pada_span) + 1)
    return NAKSHATRAS[index], pada, NAKSHATRA_DEITIES[index]


def get_house_position(planet_lon: float, asc_lon: float) -> int:
    """Whole-sign house position (1-12)."""
    asc_sign, _ = lon_to_sign_degrees(asc_lon)
    planet_sign, _ = lon_to_sign_degrees(planet_lon)
    return ((ZODIAC_SIGNS.index(planet_sign) - ZODIAC_SIGNS.index(asc_sign)) % 12) + 1


def calculate_planet_positions(
    t: TimePoint,
    ayanamsa: float,
    ascendant: float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> list[PlanetPosition]:
    """Calculate sidereal positions for all 9 Vedic grahas."""
    e = _resolve_eph(eph)
    positions: list[PlanetPosition] = []

    for name in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"):
        body = _BODY_MAP[name]
        pos = _app.apparent(e, body, t.tt, precession=precession, nutation=nutation)
        sidereal_lon = tropical_to_sidereal(float(pos.lon), ayanamsa)
        house = get_house_position(sidereal_lon, ascendant)
        sign, sign_degrees = lon_to_sign_degrees(sidereal_lon)
        nakshatra, pada, deity = lon_to_nakshatra(sidereal_lon)
        dignities = calculate_dignities(name, sign, sign_degrees)
        motion_type = get_motion_type(
            name, t, eph=e, precession=precession, nutation=nutation
        )
        positions.append(
            PlanetPosition(
                celestial_body=name,
                sign=sign,
                sign_degrees=sign_degrees,
                nakshatra=nakshatra,
                pada=pada,
                nakshatra_deity=deity,
                house=house,
                motion_type=motion_type,
                shadbala={},
                dignities=dignities,
                conjuncts=[],
                aspects={"gives": [], "receives": []},
            )
        )

    rahu_tropical = calculate_mean_node_longitude(t, nutation=nutation)
    rahu_sidereal = tropical_to_sidereal(rahu_tropical, ayanamsa)
    ketu_sidereal = (rahu_sidereal + 180.0) % 360.0
    for name, sidereal_lon in (("Rahu", rahu_sidereal), ("Ketu", ketu_sidereal)):
        house = get_house_position(sidereal_lon, ascendant)
        sign, sign_degrees = lon_to_sign_degrees(sidereal_lon)
        nakshatra, pada, deity = lon_to_nakshatra(sidereal_lon)
        dignities = calculate_dignities(name, sign, sign_degrees)
        positions.append(
            PlanetPosition(
                celestial_body=name,
                sign=sign,
                sign_degrees=sign_degrees,
                nakshatra=nakshatra,
                pada=pada,
                nakshatra_deity=deity,
                house=house,
                motion_type="retrograde",
                shadbala={},
                dignities=dignities,
                conjuncts=[],
                aspects={"gives": [], "receives": []},
            )
        )

    return positions


# ---- Sunrise / Sunset / Day-Night / Solar Ingress -------------------------
def _local_hour(event_utc: datetime, person: Person) -> float:
    """UTC instant as hours after the birth date's local midnight."""
    local = event_utc.replace(tzinfo=None) + timedelta(
        hours=person.timezone_offset or 0.0
    )
    local_midnight = person.birth_datetime.replace(
        tzinfo=None, hour=0, minute=0, second=0, microsecond=0
    )
    return (local - local_midnight).total_seconds() / 3600.0


def _local_midnight_utc(person: Person) -> datetime:
    local_midnight = person.birth_datetime.replace(
        tzinfo=None, hour=0, minute=0, second=0, microsecond=0
    )
    return local_midnight - timedelta(hours=person.timezone_offset or 0.0)


def _birth_utc(person: Person) -> datetime:
    local = person.birth_datetime.replace(tzinfo=None)
    return local - timedelta(hours=person.timezone_offset or 0.0)


def _sun_alt_and_ha(
    eph: Ephemeris,
    jd_ut: np.ndarray,
    dt_days: float,
    latitude: float,
    longitude: float,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized apparent topocentric solar altitude (deg) and hour angle (rad)."""
    ut1 = np.atleast_1d(np.asarray(jd_ut, dtype=float))
    tt = ut1 + dt_days
    sun = _app.apparent(eph, "sun", tt, precession=precession, nutation=nutation)
    ra_rad = np.radians(sun.ra)
    dec_rad = np.radians(sun.dec)
    gast = _gast_rad(tt, ut1, precession=precession, nutation=nutation)
    lst = gast + math.radians(longitude)
    ha = lst - ra_rad
    lat_rad = math.radians(latitude)
    sin_alt = np.sin(lat_rad) * np.sin(dec_rad) + np.cos(lat_rad) * np.cos(dec_rad) * np.cos(ha)
    alt_rad = np.arcsin(np.clip(sin_alt, -1.0, 1.0))
    # Diurnal horizontal parallax (~8.8" at horizon)
    parallax_rad = (_EARTH_RADIUS_KM / (sun.dist * eph.au)) * np.cos(alt_rad)
    alt_deg = np.degrees(alt_rad - parallax_rad)
    return alt_deg, ha


def sun_altitude_degrees(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Apparent altitude of the Sun's centre at the birth instant (degrees)."""
    e = _resolve_eph(eph)
    t = time_from_utc(_birth_utc(person))
    alt, _ = _sun_alt_and_ha(
        e,
        np.array([t.ut1]),
        t.tt - t.ut1,
        person.latitude,
        person.longitude,
        precession=precession,
        nutation=nutation,
    )
    return float(alt[0])


def is_birth_daytime(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> bool:
    """True when the Sun's apparent centre is at or above -0.8333 deg."""
    return (
        sun_altitude_degrees(
            person, eph=eph, precession=precession, nutation=nutation
        )
        >= _SUNRISE_ALT_DEG
    )


def _clamp_sun_window(
    eph: Ephemeris, lo_tt: float, hi_tt: float, ref_tt: float
) -> tuple[float, float]:
    """Clamp a TT search interval to the loaded Sun & Earth coverage containing
    `ref_tt` (with a small margin for light-time and state finite differences)."""
    if not hasattr(eph, "coverage"):
        return lo_tt, hi_tt
    margin = 0.05  # days (> Sun light-time ~0.006d + velocity step)
    spans = eph.coverage("sun")
    if hasattr(eph, "bodies") and "earth" in eph.bodies:
        earth_spans = eph.coverage("earth")
        # Intersect sun and earth intervals
        inter = []
        i = j = 0
        while i < len(spans) and j < len(earth_spans):
            a = max(spans[i][0], earth_spans[j][0])
            b = min(spans[i][1], earth_spans[j][1])
            if a < b:
                inter.append((a, b))
            if spans[i][1] < earth_spans[j][1]:
                i += 1
            else:
                j += 1
        spans = inter
    for s_lo, s_hi in spans:
        if s_lo <= ref_tt <= s_hi:
            return max(lo_tt, s_lo + margin), min(hi_tt, s_hi - margin)
    return lo_tt, hi_tt


def _solar_culmination(
    person: Person,
    upper: bool,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Local hour of the Sun's upper (noon) or lower (midnight) culmination."""
    e = _resolve_eph(eph)
    start_utc = _local_midnight_utc(person)
    t_ref = time_from_utc(start_utc)
    dt_days = t_ref.tt - t_ref.ut1
    lo_tt, hi_tt = _clamp_sun_window(e, t_ref.tt - 0.25, t_ref.tt + 1.25, t_ref.tt)
    jd0, jd1 = lo_tt - dt_days, hi_tt - dt_days
    if jd1 <= jd0:
        return 12.0 if upper else 0.0
    n_pts = max(3, int(round((jd1 - jd0) * 144.0)) + 1)
    grid = np.linspace(jd0, jd1, n_pts)  # ~10-minute step
    _, ha = _sun_alt_and_ha(
        e, grid, dt_days, person.latitude, person.longitude, precession, nutation
    )
    # Upper culmination: ha crosses 0 from - to +
    # Lower culmination: ha crosses pi from - to +
    wrapped = ((ha + math.pi) % (2.0 * math.pi)) - math.pi if upper else (ha % (2.0 * math.pi)) - math.pi

    hours: list[float] = []
    for i in range(len(grid) - 1):
        a, b = float(wrapped[i]), float(wrapped[i + 1])
        if a <= 0.0 < b and (b - a) < math.pi:
            lo, hi = float(grid[i]), float(grid[i + 1])
            for _ in range(20):
                mid = 0.5 * (lo + hi)
                _, hm = _sun_alt_and_ha(
                    e, np.array([mid]), dt_days, person.latitude, person.longitude, precession, nutation
                )
                wm = float(
                    ((hm[0] + math.pi) % (2.0 * math.pi)) - math.pi
                    if upper
                    else (hm[0] % (2.0 * math.pi)) - math.pi
                )
                if wm <= 0.0:
                    lo = mid
                else:
                    hi = mid
            hours.append(_local_hour(_jd_ut_to_utc_datetime(0.5 * (lo + hi)), person))

    if not hours:
        return 12.0 if upper else 0.0
    return min(hours, key=lambda h: abs(h - 12.0))


def _solar_events(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> list[tuple[float, int]]:
    """Return nearby solar horizon crossings as `(local_hour, state)` where
    state=1 is sunrise and state=0 is sunset."""
    e = _resolve_eph(eph)
    start_utc = _local_midnight_utc(person)
    t_ref = time_from_utc(start_utc)
    dt_days = t_ref.tt - t_ref.ut1
    lo_tt, hi_tt = _clamp_sun_window(e, t_ref.tt - 2.0, t_ref.tt + 3.0, t_ref.tt)
    jd0, jd1 = lo_tt - dt_days, hi_tt - dt_days
    if jd1 <= jd0:
        return []
    n_pts = max(3, int(round((jd1 - jd0) * 144.0)) + 1)
    grid = np.linspace(jd0, jd1, n_pts)  # ~10-minute step
    alt, _ = _sun_alt_and_ha(
        e, grid, dt_days, person.latitude, person.longitude, precession, nutation
    )
    f = alt - _SUNRISE_ALT_DEG

    events: list[tuple[float, int]] = []
    for i in range(len(grid) - 1):
        fa, fb = float(f[i]), float(f[i + 1])
        if (fa < 0.0) == (fb < 0.0):
            continue
        state = 1 if fa < 0.0 else 0
        lo, hi = float(grid[i]), float(grid[i + 1])
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            am, _ = _sun_alt_and_ha(
                e, np.array([mid]), dt_days, person.latitude, person.longitude, precession, nutation
            )
            fm = float(am[0]) - _SUNRISE_ALT_DEG
            if (fm < 0.0) == (fa < 0.0):
                lo = mid
            else:
                hi = mid
        events.append((_local_hour(_jd_ut_to_utc_datetime(0.5 * (lo + hi)), person), state))
    return events


def get_sunrise_sunset(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> tuple[float, float]:
    """Sunrise and sunset as hours after the birth date's local midnight.
    Handles polar night, midnight sun, and UTC midnight rollovers identically
    to jyotishganit."""
    e = _resolve_eph(eph)
    events = _solar_events(person, eph=e, precession=precession, nutation=nutation)
    sunrises = [hour for hour, state in events if state == 1]
    sunsets = [hour for hour, state in events if state == 0]
    civil_sunrises = [hour for hour in sunrises if 0.0 <= hour < 24.0]
    civil_sunsets = [hour for hour in sunsets if 0.0 <= hour < 24.0]

    if civil_sunrises:
        sunrise = civil_sunrises[0]
        later_sunsets = [hour for hour in sunsets if hour > sunrise]
        sunset = later_sunsets[0] if later_sunsets else sunrise + 24.0
        return sunrise, min(sunset, sunrise + 24.0)

    if civil_sunsets:
        sunset = civil_sunsets[0]
        earlier_sunrises = [hour for hour in sunrises if hour < sunset]
        sunrise = earlier_sunrises[-1] if earlier_sunrises else sunset - 24.0
        return max(sunrise, sunset - 24.0), sunset

    anchor = _solar_culmination(
        person,
        upper=not is_birth_daytime(person, eph=e, precession=precession, nutation=nutation),
        eph=e,
        precession=precession,
        nutation=nutation,
    )
    return anchor, anchor


def get_day_night_period(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> tuple[bool, float, float]:
    """Return `(is_day, period_start_hour, period_duration_hours)`."""
    e = _resolve_eph(eph)
    is_day = is_birth_daytime(person, eph=e, precession=precession, nutation=nutation)
    birth_hour = (
        person.birth_datetime.hour
        + person.birth_datetime.minute / 60.0
        + person.birth_datetime.second / 3600.0
    )
    events = _solar_events(person, eph=e, precession=precession, nutation=nutation)
    start_state = 1 if is_day else 0
    end_state = 0 if is_day else 1
    starts = [
        hour for hour, state in events if state == start_state and hour <= birth_hour
    ]
    ends = [hour for hour, state in events if state == end_state and hour > birth_hour]

    if starts and ends:
        start = starts[-1]
        duration = min(24.0, ends[0] - start)
        if duration > 0.0:
            return is_day, start, duration

    if starts:
        return is_day, starts[-1], 24.0

    if ends:
        return is_day, ends[0] - 24.0, 24.0

    anchor = _solar_culmination(
        person, upper=not is_day, eph=e, precession=precession, nutation=nutation
    )
    return is_day, anchor, 24.0


def calculate_solar_ingress(
    solar_longitude: float,
    year: int,
    eph: Ephemeris | None = None,
    *,
    sidereal: bool = False,
    before: datetime | None = None,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> datetime:
    """UTC datetime when the apparent Sun enters `solar_longitude` (deg).

    If `before` (UTC datetime) is given, finds the most recent ingress on or
    before `before` (searching back 380 days, clamped to ephemeris coverage).
    Otherwise searches calendar `year` (clamped to coverage). When
    `sidereal=True`, uses True Chitra Paksha sidereal longitude (Spica = 180°).
    """
    e = _resolve_eph(eph)
    ayanamsa_arg = "spica" if sidereal else None
    if before is not None:
        t_end = time_from_utc(before)
        t_start_tt = t_end.tt - 380.0
        dt_days = t_end.tt - t_end.ut1
        lo_tt, hi_tt = _clamp_sun_window(e, t_start_tt, t_end.tt, t_end.tt)
    else:
        t_start = time_from_utc(datetime(year, 1, 1, 0, 0, 0))
        t_end = time_from_utc(datetime(year + 1, 1, 1, 0, 0, 0))
        dt_days = t_start.tt - t_start.ut1
        ref_tt = 0.5 * (t_start.tt + t_end.tt)
        lo_tt, hi_tt = _clamp_sun_window(e, t_start.tt, t_end.tt, ref_tt)

    if hi_tt <= lo_tt:
        return before.replace(tzinfo=None) if before is not None else datetime(year, 3, 21)

    n_days = max(3, int(math.ceil(hi_tt - lo_tt)) + 1)
    grid = np.linspace(lo_tt, hi_tt, n_days)
    lons = _app.apparent(
        e, "sun", grid, precession=precession, nutation=nutation, ayanamsa=ayanamsa_arg
    ).lon
    diffs = ((lons - solar_longitude + 180.0) % 360.0) - 180.0

    # Walk backward when `before` is set so we pick the most recent ingress
    indices = range(len(grid) - 2, -1, -1) if before is not None else range(len(grid) - 1)
    for i in indices:
        d0, d1 = float(diffs[i]), float(diffs[i + 1])
        if (d0 < 0.0 <= d1 or (i == 0 and d0 == 0.0)) and (d1 - d0) < 90.0:
            if d1 == 0.0:
                return _jd_ut_to_utc_datetime(float(grid[i + 1]) - dt_days)
            if d0 == 0.0:
                return _jd_ut_to_utc_datetime(float(grid[i]) - dt_days)
            lo, hi = float(grid[i]), float(grid[i + 1])
            for _ in range(22):
                mid = 0.5 * (lo + hi)
                lm = float(
                    _app.apparent(
                        e,
                        "sun",
                        mid,
                        precession=precession,
                        nutation=nutation,
                        ayanamsa=ayanamsa_arg,
                    ).lon
                )
                dm = ((lm - solar_longitude + 180.0) % 360.0) - 180.0
                if abs(dm) < 1e-6:
                    lo = hi = mid
                    break
                if dm < 0.0:
                    lo = mid
                else:
                    hi = mid
            return _jd_ut_to_utc_datetime(0.5 * (lo + hi) - dt_days)

    return before.replace(tzinfo=None) if before is not None else datetime(year, 3, 21)


def get_solar_ingress_weekday(
    solar_longitude: float,
    year: int,
    eph: Ephemeris | None = None,
    *,
    sidereal: bool = False,
    before: datetime | None = None,
    timezone_offset: float = 0.0,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> int:
    """Vedic weekday index (0=Sunday..6=Saturday) of the solar ingress."""
    ingress_utc = calculate_solar_ingress(
        solar_longitude,
        year,
        eph=eph,
        sidereal=sidereal,
        before=before,
        precession=precession,
        nutation=nutation,
    )
    local_ingress = ingress_utc + timedelta(hours=timezone_offset)
    return (local_ingress.weekday() + 1) % 7


def calculate_all_positions(
    person: Person,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    delta_t: float | None = None,
) -> tuple[AyanamsaModel, float, list[PlanetPosition]]:
    """Compute True Chitra Paksha ayanamsa, sidereal ascendant, and 9 grahas."""
    e = _resolve_eph(eph)
    t = time_from_datetime(
        person.birth_datetime, person.timezone_offset, delta_t=delta_t
    )
    ayanamsa_value = calculate_ayanamsa(
        t, eph=e, precession=precession, nutation=nutation
    )
    ayanamsa = AyanamsaModel(name="True Chitra Paksha", value=ayanamsa_value)
    asc_lon = calculate_ascendant(
        t,
        person.latitude,
        person.longitude,
        ayanamsa_value,
        precession=precession,
        nutation=nutation,
    )
    planets = calculate_planet_positions(
        t, ayanamsa_value, asc_lon, eph=e, precession=precession, nutation=nutation
    )
    return ayanamsa, asc_lon, planets


__all__ = [
    "TimePoint",
    "set_default_ephemeris",
    "get_default_ephemeris",
    "delta_t_seconds",
    "time_from_utc",
    "time_from_datetime",
    "calculate_ayanamsa",
    "tropical_to_sidereal",
    "calculate_obliquity",
    "calculate_true_obliquity",
    "calculate_ascendant",
    "calculate_mean_node_longitude",
    "get_planet_velocity",
    "get_motion_type",
    "get_planet_declination",
    "get_planet_longitude",
    "calculate_planet_positions",
    "calculate_dignities",
    "lon_to_sign_degrees",
    "lon_to_nakshatra",
    "get_house_position",
    "sun_altitude_degrees",
    "is_birth_daytime",
    "get_sunrise_sunset",
    "get_day_night_period",
    "calculate_solar_ingress",
    "get_solar_ingress_weekday",
    "calculate_all_positions",
]
