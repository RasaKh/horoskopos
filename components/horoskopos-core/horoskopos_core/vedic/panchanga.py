# SPDX-License-Identifier: MIT
# Derived from northtara/jyotishganit (https://github.com/northtara/jyotishganit)
# Copyright (c) 2024 NorthTara Research
# Adapted for horoskopos-core (.heph / ERFA backend).
"""Panchanga (five-limb Vedic almanac) calculations backed by horoskopos-core."""
from __future__ import annotations

import math
from datetime import datetime

from ..ephem import Ephemeris
from .astro import get_planet_longitude, time_from_datetime
from .constants import (
    FIXED_KARANAS,
    MOVABLE_KARANAS,
    NAKSHATRA_DEITIES,
    NAKSHATRAS,
    TITHI_NAMES,
    VAARA_NAMES,
    YOGA_NAMES,
)
from .models import Panchanga


def solar_longitude(
    t,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    return get_planet_longitude("Sun", t, eph=eph, precession=precession, nutation=nutation)


def lunar_longitude(
    t,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    return get_planet_longitude("Moon", t, eph=eph, precession=precession, nutation=nutation)


def get_lunar_phase(
    t,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float:
    """Lunar phase (Moon - Sun) in degrees [0, 360)."""
    sun_lon = solar_longitude(t, eph=eph, precession=precession, nutation=nutation)
    moon_lon = lunar_longitude(t, eph=eph, precession=precession, nutation=nutation)
    return (moon_lon - sun_lon) % 360.0


def _tithi_from_longitudes(sun_lon: float, moon_lon: float) -> str:
    moon_phase = (moon_lon - sun_lon) % 360.0
    tithi_num = min(30, math.floor(moon_phase / 12.0) + 1)
    return TITHI_NAMES[tithi_num - 1]


def _nakshatra_from_longitude(moon_lon: float, ayanamsa: float) -> str:
    sidereal = (moon_lon - ayanamsa) % 360.0
    idx = int(sidereal / (360.0 / 27.0)) % 27
    return NAKSHATRAS[idx]


def _yoga_from_longitudes(sun_lon: float, moon_lon: float, ayanamsa: float) -> str:
    s_sid = (sun_lon - ayanamsa) % 360.0
    m_sid = (moon_lon - ayanamsa) % 360.0
    yoga_lon = (s_sid + m_sid) % 360.0
    idx = int(yoga_lon / (360.0 / 27.0)) % 27
    return YOGA_NAMES[idx]


def _karana_from_longitudes(sun_lon: float, moon_lon: float) -> str:
    longitude_diff = (moon_lon - sun_lon) % 360.0
    K = int(longitude_diff / 6.0)
    k_mod = K % 60
    if k_mod in (57, 58, 59, 0):
        fixed_index = 60 if k_mod == 0 else k_mod
        return FIXED_KARANAS[fixed_index - 57]
    remainder = K % 7
    if remainder == 0:
        remainder = 7
    return MOVABLE_KARANAS[remainder - 1]


def calculate_tithi(
    birth_datetime: datetime,
    timezone_offset: float | None = None,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> str:
    """Calculate Tithi from Sun-Moon phase."""
    t = time_from_datetime(birth_datetime, timezone_offset)
    return _tithi_from_longitudes(
        solar_longitude(t, eph=eph, precession=precession, nutation=nutation),
        lunar_longitude(t, eph=eph, precession=precession, nutation=nutation),
    )


def calculate_nakshatra(
    birth_datetime: datetime,
    timezone_offset: float | None,
    ayanamsa: float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> str:
    """Calculate Nakshatra from Moon position."""
    t = time_from_datetime(birth_datetime, timezone_offset)
    return _nakshatra_from_longitude(
        lunar_longitude(t, eph=eph, precession=precession, nutation=nutation),
        ayanamsa,
    )


def calculate_yoga(
    birth_datetime: datetime,
    timezone_offset: float | None,
    ayanamsa: float,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> str:
    """Calculate Yoga from combined sidereal Sun + Moon longitude."""
    t = time_from_datetime(birth_datetime, timezone_offset)
    return _yoga_from_longitudes(
        solar_longitude(t, eph=eph, precession=precession, nutation=nutation),
        lunar_longitude(t, eph=eph, precession=precession, nutation=nutation),
        ayanamsa,
    )


def calculate_karana(
    birth_datetime: datetime,
    timezone_offset: float | None = None,
    eph: Ephemeris | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> str:
    """Calculate Karana from Moon-Sun longitude difference."""
    t = time_from_datetime(birth_datetime, timezone_offset)
    return _karana_from_longitudes(
        solar_longitude(t, eph=eph, precession=precession, nutation=nutation),
        lunar_longitude(t, eph=eph, precession=precession, nutation=nutation),
    )


def calculate_vaara(birth_datetime: datetime) -> str:
    """Calculate Vaara (Vedic weekday) from date."""
    return VAARA_NAMES[(birth_datetime.weekday() + 1) % 7]


def lon_to_nakshatra_full(longitude: float) -> tuple[str, int, str]:
    """Convert sidereal longitude to `(nakshatra_name, pada, deity_name)`."""
    lon = longitude % 360.0
    nakshatra_size = 360.0 / 27.0
    nakshatra_index = int(lon / nakshatra_size) % 27
    position_in_nakshatra = lon % nakshatra_size
    pada = min(4, int(position_in_nakshatra / (nakshatra_size / 4.0)) + 1)
    return NAKSHATRAS[nakshatra_index], pada, NAKSHATRA_DEITIES[nakshatra_index]


def create_panchanga(
    birth_datetime: datetime,
    timezone_offset: float | None,
    ayanamsa: float,
    eph: Ephemeris | None = None,
    *,
    sun_tropical_lon: float | None = None,
    moon_tropical_lon: float | None = None,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> Panchanga:
    """Create a `Panchanga` object with all five limbs."""
    if sun_tropical_lon is None or moon_tropical_lon is None:
        t = time_from_datetime(birth_datetime, timezone_offset)
        if sun_tropical_lon is None:
            sun_tropical_lon = solar_longitude(
                t, eph=eph, precession=precession, nutation=nutation
            )
        if moon_tropical_lon is None:
            moon_tropical_lon = lunar_longitude(
                t, eph=eph, precession=precession, nutation=nutation
            )
    return Panchanga(
        tithi=_tithi_from_longitudes(sun_tropical_lon, moon_tropical_lon),
        nakshatra=_nakshatra_from_longitude(moon_tropical_lon, ayanamsa),
        yoga=_yoga_from_longitudes(sun_tropical_lon, moon_tropical_lon, ayanamsa),
        karana=_karana_from_longitudes(sun_tropical_lon, moon_tropical_lon),
        vaara=calculate_vaara(birth_datetime),
    )


def calculate_panchanga_at_birth(
    birth_datetime: datetime,
    timezone_offset: float | None,
    ayanamsa: float,
    eph: Ephemeris | None = None,
) -> dict[str, str]:
    p = create_panchanga(birth_datetime, timezone_offset, ayanamsa, eph=eph)
    return {
        "tithi": p.tithi,
        "nakshatra": p.nakshatra,
        "yoga": p.yoga,
        "karana": p.karana,
        "vaara": p.vaara,
    }
