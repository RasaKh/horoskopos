# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Clean-room non-AGPL verification suite for traditional doctrine, fact sheet, forecast, and lunations."""

import warnings

import pytest

from horoskopos import Subject
from horoskopos.facts import build_facts, to_markdown
from horoskopos.forecast import forecast
from horoskopos.lunations import _jd, lunations, progressed_lunation, to_markdown as lunations_md
from horoskopos.traditional import SIGNS, Traditional, sign_of

warnings.filterwarnings("ignore")


@pytest.fixture(scope="module")
def night():
    return Subject(1998, 9, 5, 20, 5, lat=38.08, lon=46.2919, tz="Asia/Tehran", house_system="W")


@pytest.fixture(scope="module")
def day():
    return Subject(1990, 7, 15, 12, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul", house_system="W")


# ------------------------------------------------------------ sect, lots
def test_sect_and_lots_night(night):
    t = Traditional(night)
    assert not t.is_day and t.sect()["sect_light"] == "Moon"
    lots = t.lots()
    assert SIGNS[sign_of(lots["Fortune"])] == "Libra" and abs(lots["Fortune"] % 30 - 2.27) < 0.05
    assert SIGNS[sign_of(lots["Spirit"])] == "Virgo"


def test_sect_and_lots_day(day):
    t = Traditional(day)
    assert t.is_day and t.sect()["benefic_of_sect"] == "Jupiter"
    p = day.positions()
    expected = (t.asc + p["Moon"].lon - p["Sun"].lon) % 360  # day formula
    assert abs(t.lots()["Fortune"] - expected) < 1e-9


# ------------------------------------------------------------ aspects
def test_sign_vs_degree_aspects(night):
    t = Traditional(night)
    sign_pairs = {(a.a, a.b, a.kind) for a in t.aspects("sign")}
    assert ("Moon", "Venus", "opposition") not in sign_pairs           # Pisces/Leo: aversion
    assert ("Moon", "Venus", "6th/8th") in t.aversions()
    deg = {(a.a, a.b): a for a in t.aspects("degree")}
    assert deg[("Moon", "Venus")].out_of_sign and deg[("Moon", "Venus")].kind == "opposition"
    sq = next(a for a in t.aspects("sign") if {a.a, a.b} == {"Mars", "Saturn"})
    assert sq.kind == "square" and sq.overcoming == "Saturn"               # Taurus is 10th from Leo


def test_dignities_and_phase(night):
    t = Traditional(night)
    d = t.dignities()
    assert d["Jupiter"]["dignities"] == ["domicile"] and d["Jupiter"]["lilly_score"] == 5
    assert d["Moon"]["dignities"] == ["triplicity_secondary"] and not d["Moon"]["peregrine"]
    assert d["Mars"]["bound_lord"] == "Venus" and d["Mars"]["face_lord"] == "Jupiter"
    assert t.solar_phase()["Venus"]["state"] == "under the beams"
    assert t.solar_phase()["Mercury"]["oriental"]


def test_receptions_rulers_dispositors(night):
    t = Traditional(night)
    rec = t.receptions()
    assert any(r["type"] == "mutual" and {r["a"], r["b"]} == {"Sun", "Mercury"} and r["in_aspect"] is None for r in rec)
    assert any(r.get("receiver") == "Jupiter" and r.get("received") == "Moon" for r in rec)
    rulers = {r["house"]: r for r in t.house_rulers()}
    assert rulers[7]["lord"] == "Mercury" and not rulers[7]["lord_sees_house"]
    assert t.dispositors()["final_dispositors"] == ["Jupiter"]


# ------------------------------------------------------------ facts
def test_facts_markdown(night):
    f = build_facts(night, when="2026-12-06T07:00")
    assert f["time_lords"]["profection"]["lord_of_year"] == "Moon"
    assert f["sensitivity_minutes"]["ASC"]["later"] == 22
    md = to_markdown(f)
    for section in ("## Sect", "## Placements", "## House rulers", "## Aspects by sign", "## Aversions",
                    "## Receptions", "## Lots", "## Modern layer", "## Midpoint hits", "## Time lords"):
        assert section in md
    assert any(h["point"] == "Neptune" and h["midpoint"] == "Jupiter/Pluto" for h in f["uranian_midpoints"])


# ------------------------------------------------------------ forecast
def test_forecast(night):
    fc = forecast(night, "2026-09-05", "2027-09-05")
    titles = [e.title for e in fc.events]
    ecl = [e for e in fc.by_kind("eclipses") if e.date.startswith("2027-08-02")]
    assert ecl and "total solar" in ecl[0].title and any("Mars" in c for c in ecl[0].detail["contacts"])
    jm = [e for e in fc.by_kind("transits") if e.detail["mover"] == "Jupiter" and e.detail["target"] == "Mercury"
          and e.detail["aspect"] == "conjunction"]
    assert len(jm) == 3 and all(e.detail.get("pass", "").endswith("of 3") for e in jm)
    assert any("lord of year Moon" in x for x in titles)
    assert fc.by_kind("returns") and fc.by_kind("releasing") and fc.by_kind("firdaria") is not None
    top = max(fc.clusters(), key=lambda c: c["score"])
    assert top["start"].year == 2027 and top["start"].month in (6, 7, 8)


def test_forecast_location_changes_return_only(night):
    a = forecast(night, "2026-09-01", "2026-09-30")
    b = forecast(night, "2026-09-01", "2026-09-30", location=(41.01, 28.98))
    ra, rb = a.by_kind("returns")[0], b.by_kind("returns")[0]
    assert ra.date == rb.date and ra.detail["asc"] != rb.detail["asc"]
    strip = lambda f: [(e.date, e.title) for e in f.events if e.kind != "returns"]  # noqa: E731
    assert strip(a) == strip(b)


def test_relocated_keeps_planets_moves_angles(night):
    r = night.relocated(41.01, 28.98)
    assert abs(r.jd_ut - night.jd_ut) < 1e-9
    assert abs(r.positions()["Mars"].lon - night.positions()["Mars"].lon) < 1e-6
    assert abs(r.angles()["ASC"] - night.angles()["ASC"]) > 1


# ------------------------------------------------------------ lunations
def test_lunations_count_and_order(night):
    ls = lunations(night, "2026-12-01", "2027-09-01", time_lords=False)
    jds = [_jd(x.date[:16]) for x in ls]
    assert len(ls) == 19
    assert jds == sorted(jds)
    assert all(x.kind in ("new moon", "full moon") for x in ls)
    assert all(a.kind != b.kind for a, b in zip(ls, ls[1:]))


def test_lunation_contents(night):
    ls = lunations(night, "2027-02-15", "2027-02-25")
    fm = next(x for x in ls if x.kind == "full moon")
    assert fm.eclipse == "penumbral lunar eclipse" and fm.axis == (7, 1)
    assert any(c["natal"] == "Moon" and c["orb"] < 1 for c in fm.contacts)
    assert any("lord of the year" in x for x in fm.time_lord_links)
    pl = progressed_lunation(night, "2026-12-06")
    assert pl["phase"] == "gibbous" and pl["next_progressed_full_moon"].startswith("2028")
    assert "full moon" in lunations_md(ls)


def test_forecast_includes_lunations(night):
    fc = forecast(night, "2026-12-01", "2027-03-01")
    lun = fc.by_kind("lunations")
    assert lun and not any("eclipse" in (e.detail.get("eclipse") or "") for e in lun)
