# SPDX-License-Identifier: MIT
# Derived from northtara/jyotishganit (https://github.com/northtara/jyotishganit)
# Copyright (c) 2024 NorthTara Research
# Adapted for horoskopos-core (.heph / ERFA backend).
"""Utility functions for horoskopos_core.vedic."""
from __future__ import annotations

from .constants import NAKSHATRA_DEITIES, NAKSHATRAS, ZODIAC_SIGNS


def longitude_to_zodiac(longitude: float) -> tuple[str, float]:
    """Convert ecliptic longitude to Zodiac Sign and degrees within sign."""
    lon = float(longitude) % 360.0
    sign_index = int(lon // 30.0) % 12
    degrees = lon % 30.0
    return ZODIAC_SIGNS[sign_index], degrees


def longitude_to_nakshatra(longitude: float) -> tuple[str, int, str]:
    """Convert ecliptic longitude to Nakshatra, Pada (1-4), and Deity."""
    lon = float(longitude) % 360.0
    span = 360.0 / 27.0
    pada_span = span / 4.0
    index = int(lon / span) % 27
    remainder = lon % span
    pada = min(4, int(remainder / pada_span) + 1)
    return NAKSHATRAS[index], pada, NAKSHATRA_DEITIES[index]


def normalize_angle(angle: float) -> float:
    """Normalize angle to [0, 360) degrees."""
    return float(angle) % 360.0


def get_house_position(planet_lon: float, asc_lon: float) -> int:
    """Calculate whole-sign / equal house offset (1-12)."""
    diff = (float(planet_lon) - float(asc_lon)) % 360.0
    return int(diff // 30.0) + 1
