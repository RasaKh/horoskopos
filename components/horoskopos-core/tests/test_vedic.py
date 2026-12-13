# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Unit tests for built-in Vedic astrology calculations (no external downloads)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from horoskopos_core.vedic import (
    ashtakavarga,
    constants,
    divisional,
    models,
    strengths,
    utils,
)


def test_divisional_and_strengths_varga_parity():
    for div in (2, 3, 4, 7, 9, 10, 12, 16, 20, 24, 27, 30, 40, 45, 60):
        for s_idx, sign in enumerate(constants.ZODIAC_SIGNS):
            for deg in (0.0, 4.9, 5.0, 15.0, 23.333333333333332, 29.9):
                lon = s_idx * 30.0 + deg
                assert strengths.get_varga_sign(lon, div) == divisional.compute_divisional_position_for_type(
                    sign, lon % 30.0, f"D{div}"
                )
    assert divisional.navamsa_from_long("Aries", 70 / 3)[1] == "Libra"


def test_ashtakavarga_parashara_totals():
    natal = {"Sun": 4, "Moon": 3, "Mars": 7, "Mercury": 2, "Jupiter": 11, "Venus": 1, "Saturn": 9, "Lagna": 0}
    av = ashtakavarga.calculate_ashtakavarga(natal)
    assert sum(av["sav"].values()) == 337
    assert sum(av["bhav"]["Sun"].values()) == 48
    assert sum(av["bhav"]["Moon"].values()) == 49


def test_directional_bphs_sputa_drishti():
    assert strengths.get_sputa_drishti_degree(180, "Sun") == 60.0
    assert strengths.get_sputa_drishti_degree(90, "Mars") == 60.0
    assert strengths.get_sputa_drishti_degree(210, "Mars") == 60.0
    assert strengths.get_sputa_drishti_degree(270, "Mars") == 15.0
    assert strengths.get_sputa_drishti_degree(120, "Jupiter") == 60.0
    assert strengths.get_sputa_drishti_degree(240, "Jupiter") == 60.0
    assert strengths.get_sputa_drishti_degree(60, "Saturn") == 60.0
    assert strengths.get_sputa_drishti_degree(270, "Saturn") == 60.0


def test_planetary_relationships_and_person_serialization():
    prm = strengths.PlanetaryRelationshipMatrix()
    assert prm.get_natural_relationship("Sun", "Moon") == "MITRA"
    assert prm.get_natural_relationship("Sun", "Saturn") == "SHATRU"
    assert prm.get_natural_relationship("Sun", "Mercury") == "SAMA"

    ist = timezone(timedelta(hours=5, minutes=30))
    p = models.Person(datetime(1996, 7, 4, 9, 10, tzinfo=ist), 18.404, 75.195, location_name="Karmala", name="Test")
    assert p.timezone_offset == 5.5
    d = p.to_dict()
    assert d["birthDate"] == "1996-07-04T09:10:00+05:30"
    assert d["birthPlace"]["name"] == "Karmala"

    with pytest.raises(ValueError):
        models.Person(datetime(1996, 7, 4, 9, 10, tzinfo=ist), 18.404, 75.195, timezone_offset=0.0)


def test_utils_angle_boundaries():
    assert utils.longitude_to_zodiac(360.0) == ("Aries", 0.0)
    assert utils.longitude_to_nakshatra(360.0)[0] == "Ashwini"
    assert utils.longitude_to_nakshatra(-1.0)[0] == "Revati"
