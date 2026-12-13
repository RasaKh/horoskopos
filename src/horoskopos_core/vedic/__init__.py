# SPDX-License-Identifier: MIT
# Derived from northtara/jyotishganit (https://github.com/northtara/jyotishganit)
# Copyright (c) 2024 NorthTara Research
# Adapted for horoskopos-core (.heph / ERFA backend).
"""Built-in Vedic astrology (Jyotisha) suite for horoskopos-core.

Ported from northtara/jyotishganit (MIT License, Copyright (c) 2024 NorthTara
Research) and rewired onto horoskopos-core's compressed JPL DE441 (.heph)
ephemeris and ERFA — zero Skyfield, zero pandas, zero runtime downloads.
"""
from __future__ import annotations

from . import (
    ashtakavarga,
    aspects,
    astro,
    constants,
    divisional,
    houses,
    models,
    panchanga,
    strengths,
    utils,
    vimshottari,
)
from .astro import get_default_ephemeris, set_default_ephemeris
from .chart import (
    calculate_birth_chart,
    format_chart,
    get_birth_chart_json,
    get_birth_chart_json_string,
)
from .models import Person, VedicBirthChart

__all__ = [
    "Person",
    "VedicBirthChart",
    "calculate_birth_chart",
    "format_chart",
    "get_birth_chart_json",
    "get_birth_chart_json_string",
    "set_default_ephemeris",
    "get_default_ephemeris",
    "ashtakavarga",
    "aspects",
    "astro",
    "constants",
    "divisional",
    "houses",
    "models",
    "panchanga",
    "strengths",
    "utils",
    "vimshottari",
]
