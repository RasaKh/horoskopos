# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Tests for horoskopos.relationships (synastry, composite, davison, to_markdown)."""

from __future__ import annotations

import datetime as dt
import math
import warnings

import pytest

from horoskopos import Settings, Subject, capabilities
from horoskopos.relationships import (
    CompositePoint,
    HouseOverlay,
    SynastryAspect,
    composite,
    davison,
    synastry,
    to_markdown,
)
from horoskopos.traditional import DOMICILE, MOIETY, OUTER, TRAD, Traditional, sep, sign_of

warnings.filterwarnings("ignore")


def _pair() -> tuple[Subject, Subject]:
    a = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul", name="Alice")
    b = Subject(1992, 11, 3, 18, 15, lat=51.5074, lon=-0.1278, tz="Europe/London", name="Bob")
    return a, b


def test_capability_registered() -> None:
    trad_caps = {c.name: c for c in capabilities("traditional")}
    assert "Synastry, composite & Davison relationship charts" in trad_caps
    assert trad_caps["Synastry, composite & Davison relationship charts"].resolve() is synastry


def test_synastry_aspects_and_orbs() -> None:
    a, b = _pair()
    rel = synastry(a, b)
    aspects = rel["aspects"]
    assert aspects
    assert all(isinstance(x, SynastryAspect) for x in aspects)
    assert [x.orb for x in aspects] == sorted(x.orb for x in aspects)
    for x in aspects:
        assert x.kind in ("conjunction", "sextile", "square", "trine", "opposition")
        assert x.angle in (0, 60, 90, 120, 180)
        assert x.orb <= x.max_orb
        prim = x.a in ("Sun", "Moon", "ASC", "MC") or x.b in ("Sun", "Moon", "ASC", "MC")
        if x.angle in (0, 180):
            assert x.max_orb == (6.0 if prim else 5.0)
        elif x.angle in (90, 120):
            assert x.max_orb == (5.0 if prim else 4.0)
        else:
            assert x.max_orb == (4.0 if prim else 3.0)

    rel_moiety = synastry(a, b, orbs="moiety")
    for x in rel_moiety["aspects"]:
        assert x.max_orb == MOIETY.get(x.a, 2.5) + MOIETY.get(x.b, 2.5)

    rel_no_outer = synastry(a, b, include_outer=False, include_angles=False, include_nodes=False)
    for x in rel_no_outer["aspects"]:
        assert x.a in TRAD and x.b in TRAD

    with pytest.raises(ValueError, match="Unknown orbs mode"):
        synastry(a, b, orbs="invalid")


def test_synastry_out_of_sign_flag() -> None:
    # 1990-07-15 Sun is ~22.6 Cancer; 1991-01-20 Sun is ~0.0 Aquarius -> ~187 deg,
    # while 1990-07-23 Sun is ~0.4 Leo and 1991-01-19 Sun is ~29.0 Capricorn:
    # 0.4 Leo vs 29.0 Capricorn -> separation ~178.6 deg (opposition orb ~1.4 deg),
    # signs are Leo (4) and Capricorn (9) -> sign diff 5 (aversion / out of sign).
    a = Subject(1990, 7, 23, 12, 0, lat=41.0082, lon=28.9784, tz="UTC", name="LeoSun")
    b = Subject(1991, 1, 19, 12, 0, lat=41.0082, lon=28.9784, tz="UTC", name="CapSun")
    rel = synastry(a, b)
    sun_opp = [x for x in rel["aspects"] if x.a == "Sun" and x.b == "Sun" and x.kind == "opposition"]
    assert len(sun_opp) == 1
    assert sun_opp[0].out_of_sign is True


def test_synastry_directional_overlays_and_unknown_time() -> None:
    a, b = _pair()
    rel = synastry(a, b)
    ov = rel["house_overlays"]
    assert ov["a_in_b"] is not None
    assert ov["b_in_a"] is not None
    assert "Sun" in ov["a_in_b"] and "North Node" in ov["a_in_b"] and "South Node" in ov["a_in_b"]
    assert "ASC" in ov["a_in_b"] and "MC" in ov["a_in_b"]

    sun_in_b = ov["a_in_b"]["Sun"]
    assert isinstance(sun_in_b, HouseOverlay)
    assert 1 <= sun_in_b.whole_sign_house <= 12
    assert sun_in_b.quadrant_house == b.house_of(a.positions()["Sun"].lon)

    # Whole-sign receiving chart sets quadrant_house=None
    b_ws = Subject(1992, 11, 3, 18, 15, lat=51.5074, lon=-0.1278, tz="Europe/London", name="BobWS", house_system="W")
    rel_ws = synastry(a, b_ws)
    assert rel_ws["house_overlays"]["a_in_b"]["Sun"].quadrant_house is None

    # unknown_time_a=True omits a's angles and sets b_in_a=None
    rel_ua = synastry(a, b, unknown_time_a=True)
    assert rel_ua["house_overlays"]["b_in_a"] is None
    assert rel_ua["house_overlays"]["a_in_b"] is not None
    assert "ASC" not in rel_ua["house_overlays"]["a_in_b"]
    assert "MC" not in rel_ua["house_overlays"]["a_in_b"]
    assert all(x.a not in ("ASC", "MC") for x in rel_ua["aspects"])
    assert rel_ua["sect_comparison"]["a_sect"] is None
    assert rel_ua["sect_comparison"]["a_chart_ruler"] is None
    assert rel_ua["sect_comparison"]["same_sect"] is None

    # unknown_time_b=True omits b's angles and sets a_in_b=None
    rel_ub = synastry(a, b, unknown_time_b=True)
    assert rel_ub["house_overlays"]["a_in_b"] is None
    assert rel_ub["house_overlays"]["b_in_a"] is not None
    assert "ASC" not in rel_ub["house_overlays"]["b_in_a"]
    assert "MC" not in rel_ub["house_overlays"]["b_in_a"]
    assert all(x.b not in ("ASC", "MC") for x in rel_ub["aspects"])
    assert rel_ub["sect_comparison"]["b_sect"] is None
    assert rel_ub["sect_comparison"]["same_sect"] is None


def test_synastry_receptions_and_sect_comparison() -> None:
    # 1990-07-15: Moon in Aries (Mars domicile), Mars in Taurus (Venus domicile), Sun in Cancer (Moon domicile), Venus in Gemini
    # 1990-07-15 vs 1992-11-03: let's also verify mutual and one-way on an explicit pair:
    # 1990-07-15: Sun in Cancer, Moon in Aries, Mercury in Leo, Venus in Gemini, Mars in Taurus, Jupiter in Cancer
    # 1991-04-10: Sun in Aries (exaltation + Mars domicile), Mars in Gemini, Moon in Aquarius/Pisces
    a = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul", name="A")
    b = Subject(1991, 4, 10, 12, 0, lat=51.5074, lon=-0.1278, tz="Europe/London", name="B")
    rel = synastry(a, b)
    recs = rel["receptions"]
    types = {r["type"] for r in recs}
    assert "mutual" in types
    assert "one-way" in types

    ta, tb = Traditional(a), Traditional(b)
    sc = rel["sect_comparison"]
    assert sc["a_sect"] == ("day" if ta.is_day else "night")
    assert sc["b_sect"] == ("day" if tb.is_day else "night")
    assert sc["same_sect"] == (sc["a_sect"] == sc["b_sect"])
    assert sc["a_chart_ruler"] == DOMICILE[sign_of(ta.asc)]
    assert sc["b_chart_ruler"] == DOMICILE[sign_of(tb.asc)]


def test_composite_near_far_ambiguity_and_unknown_time() -> None:
    # Suns ~179 deg apart (Cancer vs Capricorn) -> ambiguous=True on Sun
    a = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul", name="Alice")
    b = Subject(1991, 1, 13, 10, 30, lat=51.5074, lon=-0.1278, tz="Europe/London", name="Bob")

    near = composite(a, b, midpoint_method="near")
    far = composite(a, b, midpoint_method="far")

    assert set(near["points"]) == set(TRAD + OUTER + ("North Node",))
    sun_near = near["points"]["Sun"]
    sun_far = far["points"]["Sun"]
    assert isinstance(sun_near, CompositePoint)
    assert 175.0 <= sun_near.separation <= 180.0
    assert sun_near.ambiguous is True
    assert abs(sep(sun_near.lon, sun_far.lon) - 180.0) < 1e-3

    # Angles and whole-sign houses
    assert near["angles"] is not None
    assert set(near["angles"]) == {"ASC", "MC"}
    assert len(near["houses"]) == 12
    assert near["houses"][0]["house"] == 1
    assert near["houses"][0]["sign"] == near["angles"]["ASC"].sign
    assert 1 <= sun_near.house <= 12

    # Internal aspects present and sorted
    assert near["aspects"]
    assert [x.orb for x in near["aspects"]] == sorted(x.orb for x in near["aspects"])

    # unknown_time=True omits angles & houses
    comp_ut = composite(a, b, unknown_time=True)
    assert comp_ut["angles"] is None
    assert comp_ut["houses"] is None
    assert all(cp.house is None for cp in comp_ut["points"].values())
    assert all(x.a not in ("ASC", "MC") and x.b not in ("ASC", "MC") for x in comp_ut["aspects"])

    # include_outer=False omits outer planets
    comp_trad = composite(a, b, include_outer=False)
    assert not (set(comp_trad["points"]) & set(OUTER))

    with pytest.raises(ValueError, match="Unknown midpoint_method"):
        composite(a, b, midpoint_method="invalid")


def test_davison_midpoint_time_and_great_circle() -> None:
    a, b = _pair()
    dav = davison(a, b, name="Alice-Bob Davison")
    assert isinstance(dav, Subject)
    assert dav.tz == "UTC"
    assert dav.name == "Alice-Bob Davison"
    assert abs(dav.jd_ut - 0.5 * (a.jd_ut + b.jd_ut)) < 1e-9
    assert dav.utc.tzinfo == dt.timezone.utc

    # Antimeridian test: great-circle midpoint of (0, 170) and (0, -170) is (0, +-180), not (0, 0)
    west = Subject(2000, 1, 1, 0, 0, lat=0.0, lon=170.0, tz="UTC", name="West")
    east = Subject(2000, 1, 3, 0, 0, lat=0.0, lon=-170.0, tz="UTC", name="East")
    dav_anti = davison(west, east)
    assert abs(dav_anti.lat) < 1e-9
    assert abs(abs(dav_anti.lon) - 180.0) < 1e-9
    assert dav_anti.utc.date() == dt.date(2000, 1, 2)

    # Antipodal fallback: (0, 0) and (0, 180) falls back to arithmetic midpoint (0, 90)
    p1 = Subject(2000, 6, 1, 12, 0, lat=0.0, lon=0.0, tz="UTC", name="P1")
    p2 = Subject(2000, 6, 1, 12, 0, lat=0.0, lon=180.0, tz="UTC", name="P2")
    dav_antipodal = davison(p1, p2)
    assert math.isfinite(dav_antipodal.lat) and math.isfinite(dav_antipodal.lon)
    assert abs(dav_antipodal.lat - 0.0) < 1e-9
    assert abs(dav_antipodal.lon - 90.0) < 1e-9


def test_to_markdown_synastry_and_composite() -> None:
    a, b = _pair()
    syn_md = to_markdown(synastry(a, b))
    assert "# Synastry: Alice × Bob" in syn_md
    assert "## Sect & Chart Rulers" in syn_md
    assert "## Cross-Chart Aspects" in syn_md
    assert "## Directional House Overlays" in syn_md
    assert "## Cross-Chart Receptions" in syn_md

    comp_md = to_markdown(composite(a, b))
    assert "# Composite: Alice × Bob" in comp_md
    assert "## Angles & Whole-Sign Houses" in comp_md
    assert "## Composite Points" in comp_md
    assert "## Internal Composite Aspects" in comp_md

    with pytest.raises(ValueError, match="Unrecognized relationship dict"):
        to_markdown({"foo": "bar"})
