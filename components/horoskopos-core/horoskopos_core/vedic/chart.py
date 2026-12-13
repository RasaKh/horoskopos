# SPDX-License-Identifier: MIT
# Derived from northtara/jyotishganit (https://github.com/northtara/jyotishganit)
# Copyright (c) 2024 NorthTara Research
# Adapted for horoskopos-core (.heph / ERFA backend).
"""Complete Vedic birth chart orchestration backed by horoskopos-core."""
from __future__ import annotations

from datetime import datetime
import json
from typing import Any

from ..ephem import Ephemeris
from . import ashtakavarga, aspects, divisional, houses, panchanga, strengths, vimshottari
from .astro import _normalize_local_and_offset, _resolve_eph, calculate_all_positions
from .constants import DIVISIONAL_CHARTS, ZODIAC_SIGNS
from .models import Person, RasiChart, VedicBirthChart
from .utils import longitude_to_nakshatra, longitude_to_zodiac


def calculate_birth_chart(
    eph: Ephemeris | None,
    birth_date: datetime,
    latitude: float,
    longitude: float,
    timezone_offset: float | None = None,
    location_name: str | None = None,
    name: str | None = None,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    delta_t: float | None = None,
    dasha_depth: int = 3,
    dasha_as_of: datetime | None = None,
) -> VedicBirthChart:
    """Calculate a complete Vedic birth chart (D1-D60, Panchanga, Shadbala,
    Ashtakavarga, Vimshottari Dashas, dignities, and Graha Drishti aspects)
    using `horoskopos_core.Ephemeris` (.heph) and ERFA."""
    e = _resolve_eph(eph)
    local_dt, offset = _normalize_local_and_offset(birth_date, timezone_offset)

    person = Person(
        birth_datetime=local_dt,
        latitude=float(latitude),
        longitude=float(longitude),
        timezone_offset=offset,
        name=name,
        location_name=location_name,
    )

    ayanamsa, asc_lon, planets = calculate_all_positions(
        person, eph=e, precession=precession, nutation=nutation, delta_t=delta_t
    )

    house_objects = houses.calculate_houses(asc_lon)
    houses.update_house_occupants(house_objects, planets)
    _, planets = aspects.calculate_all_aspects(planets, house_objects)
    houses.compute_lord_data(planets, house_objects)

    asc_sign, asc_degrees = longitude_to_zodiac(asc_lon)
    asc_nak, asc_pada, asc_deity = longitude_to_nakshatra(asc_lon)
    house_objects[0].sign_degrees = asc_degrees
    house_objects[0].nakshatra = asc_nak
    house_objects[0].pada = asc_pada
    house_objects[0].nakshatra_deity = asc_deity

    d1_chart = RasiChart(planets=planets, houses=house_objects)

    sun_p = next(p for p in planets if p.celestial_body == "Sun")
    moon_p = next(p for p in planets if p.celestial_body == "Moon")
    sun_sid = ZODIAC_SIGNS.index(sun_p.sign) * 30.0 + sun_p.sign_degrees
    moon_sid = ZODIAC_SIGNS.index(moon_p.sign) * 30.0 + moon_p.sign_degrees
    sun_trop = (sun_sid + ayanamsa.value) % 360.0
    moon_trop = (moon_sid + ayanamsa.value) % 360.0

    pancha = panchanga.create_panchanga(
        local_dt,
        offset,
        ayanamsa.value,
        eph=e,
        sun_tropical_lon=sun_trop,
        moon_tropical_lon=moon_trop,
        precession=precession,
        nutation=nutation,
    )

    div_charts = {
        chart_code.lower(): divisional.compute_divisional_chart(d1_chart, chart_code)
        for chart_code in list(DIVISIONAL_CHARTS.keys())[1:]
    }

    av = ashtakavarga.calculate_ashtakavarga_for_chart(d1_chart, asc_sign)

    strengths.calculate_all_strengths(
        d1_chart,
        person,
        eph=e,
        ayanamsa=ayanamsa.value,
        precession=precession,
        nutation=nutation,
    )

    dashas = vimshottari.calculate_vimshottari_dashas(
        local_dt,
        offset,
        float(latitude),
        float(longitude),
        ayanamsa.value,
        max_depth=dasha_depth,
        eph=e,
        moon_sidereal_lon=moon_sid,
        as_of=dasha_as_of,
        precession=precession,
        nutation=nutation,
    )

    return VedicBirthChart(
        person=person,
        ayanamsa=ayanamsa,
        panchanga=pancha,
        d1_chart=d1_chart,
        divisional_charts=div_charts,
        ashtakavarga=av,
        dashas=dashas,
    )


def format_chart(chart: VedicBirthChart) -> dict[str, Any]:
    """Format a `VedicBirthChart` as a JSON-LD dictionary."""
    return chart.to_dict()


def get_birth_chart_json(chart: VedicBirthChart) -> dict[str, Any]:
    """Convert a `VedicBirthChart` to a JSON-LD dictionary."""
    return chart.to_dict()


def get_birth_chart_json_string(chart: VedicBirthChart, indent: int = 2) -> str:
    """Convert a `VedicBirthChart` to a formatted JSON-LD string."""
    return json.dumps(chart.to_dict(), indent=indent, ensure_ascii=False)
