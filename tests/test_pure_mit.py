# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Clean-room non-AGPL verification suite: all core features run without swisseph or _vendor."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import subprocess
import sys
import warnings

import pytest

from horoskopos import Subject
from horoskopos.facts import build_facts, to_markdown
from horoskopos.forecast import forecast
from horoskopos.lunations import lunations, progressed_lunation, to_markdown as lunations_to_markdown
from horoskopos.subject import PolarHousesError
from horoskopos.timelords import firdaria, zodiacal_releasing, zr_at_date
from horoskopos.traditional import Traditional

warnings.filterwarnings("ignore")

# If an earlier test file in a legacy-agpl session already imported AGPL adapters,
# skip in-process sys.modules assertions here and rely on the fresh-subprocess check.
_PRELOADED_AGPL = (
    "swisseph" in sys.modules
    or "horoskopos._swe" in sys.modules
    or any(m == "horoskopos._vendor" or m.startswith("horoskopos._vendor.") for m in sys.modules)
)

BENCHMARK_CHARTS = {
    "istanbul-1990": dict(args=(1990, 7, 15, 10, 30), lat=41.0082, lon=28.9784, tz="Europe/Istanbul"),
    "sydney-1975": dict(args=(1975, 3, 2, 23, 5), lat=-33.8688, lon=151.2093, tz="Australia/Sydney"),
    "london-1650": dict(args=(1650, 3, 10, 6, 0), lat=51.5074, lon=-0.1278, tz="UTC"),
    "tabriz-2450": dict(args=(2450, 1, 1, 0, 0), lat=38.08, lon=46.29, tz="UTC"),
    "tromso-2000": dict(args=(2000, 12, 21, 12, 0), lat=69.6492, lon=18.9553, tz="Europe/Oslo"),
}

FACT_SHEET_PATH = pathlib.Path(__file__).parents[1] / "docs" / "examples" / "fact-sheet.json"


def _assert_no_agpl_modules() -> None:
    if _PRELOADED_AGPL:
        return
    assert "swisseph" not in sys.modules
    assert "horoskopos._swe" not in sys.modules
    vendor_mods = [
        m for m in sys.modules if m == "horoskopos._vendor" or m.startswith("horoskopos._vendor.")
    ]
    assert vendor_mods == [], f"Unexpected vendored modules loaded: {vendor_mods}"


def _make_chart(chart_name: str, **overrides) -> Subject:
    c = BENCHMARK_CHARTS[chart_name]
    return Subject(*c["args"], lat=c["lat"], lon=c["lon"], tz=c["tz"], **overrides)


@pytest.mark.parametrize("name", list(BENCHMARK_CHARTS))
def test_benchmark_charts_pure_mit(name: str) -> None:
    kw = {"polar_fallback": "O"} if name == "tromso-2000" else {}
    s = _make_chart(name, **kw)
    pos = s.positions()
    assert len(pos) >= 14
    assert "Sun" in pos and "Moon" in pos and "Pluto" in pos and "Chiron" in pos
    assert len(s.houses()) == 12
    angles = s.angles()
    assert {"ASC", "MC", "DSC", "IC", "Vertex"}.issubset(angles)
    _assert_no_agpl_modules()


@pytest.mark.parametrize("hs", ["P", "W", "K", "C", "R", "O", "E", "B", "G", "Sun on first"])
def test_house_systems_pure_mit(hs: str) -> None:
    s = _make_chart("istanbul-1990", house_system=hs)
    cusps = s.houses()
    assert len(cusps) == (36 if hs == "G" else 12)
    if hs != "G":
        placements = s.house_placements()
        assert 1 <= placements["Sun"] <= 12
    _assert_no_agpl_modules()


@pytest.mark.parametrize("ayanamsa", ["LAHIRI", "TRUE_CITRA"])
def test_sidereal_ayanamsas_pure_mit(ayanamsa: str) -> None:
    trop = _make_chart("istanbul-1990")
    sid = _make_chart("istanbul-1990", zodiac="sidereal", ayanamsa=ayanamsa)
    diff = (trop.positions()["Sun"].lon - sid.positions()["Sun"].lon) % 360.0
    assert 20.0 < diff < 26.0
    assert len(sid.houses()) == 12
    _assert_no_agpl_modules()


@pytest.mark.parametrize("perspective", ["geocentric", "topocentric", "heliocentric", "barycentric"])
def test_perspectives_pure_mit(perspective: str) -> None:
    s = _make_chart("istanbul-1990", perspective=perspective)
    pos = s.positions()
    if perspective == "heliocentric":
        assert "Sun" not in pos and "Mars" in pos
    else:
        assert "Sun" in pos and "Moon" in pos
    _assert_no_agpl_modules()


@pytest.mark.parametrize("node", ["mean", "true"])
@pytest.mark.parametrize("lilith", ["mean", "true", "interpolated"])
def test_nodes_and_lilith_pure_mit(node: str, lilith: str) -> None:
    s = _make_chart("istanbul-1990", node=node, lilith=lilith)
    pos = s.positions()
    assert "North Node" in pos and "South Node" in pos and "Lilith" in pos
    nn, sn = pos["North Node"].lon, pos["South Node"].lon
    assert abs(((sn - nn) % 360.0) - 180.0) < 1e-9
    _assert_no_agpl_modules()


def test_polar_error_and_fallback_pure_mit() -> None:
    s_err = _make_chart("tromso-2000")
    with pytest.raises(PolarHousesError):
        s_err.houses()

    s_ok = _make_chart("tromso-2000", polar_fallback="O")
    assert len(s_ok.houses()) == 12
    assert s_ok.effective_house_system == "O"
    _assert_no_agpl_modules()


def test_traditional_pure_mit() -> None:
    s = _make_chart("istanbul-1990", house_system="W")
    t = Traditional(s)
    assert t.is_day
    assert t.sect()["sect_light"] == "Sun"
    lots = t.lots()
    assert "Fortune" in lots and "Spirit" in lots
    assert t.dignities()["Jupiter"]["dignities"] == ["exaltation", "bound"]
    assert t.solar_phase()["Venus"]["oriental"]
    assert t.aspects("sign")
    assert t.aspects("degree")
    assert isinstance(t.aversions(), list)
    assert len(t.house_rulers()) == 12
    assert isinstance(t.receptions(), list)
    assert "final_dispositors" in t.dispositors()
    assert isinstance(t.testimonies(), dict)
    assert isinstance(t.enclosures(), dict)
    _assert_no_agpl_modules()


def test_timelords_and_fact_sheet_regression_pure_mit() -> None:
    fact_sheet = json.loads(FACT_SHEET_PATH.read_text(encoding="utf-8"))
    expected_tl = fact_sheet["time_lords"]

    s = _make_chart("istanbul-1990", name="Example (1990, Istanbul)")
    t = Traditional(s)
    lots = t.lots()
    when = dt.datetime.fromisoformat(expected_tl["as_of"])
    when_utc = when.astimezone(dt.timezone.utc)

    # Firdaria regression against docs/examples/fact-sheet.json
    fird_periods = firdaria(s.utc, t.is_day, end_dt=when_utc + dt.timedelta(days=1))
    active_fird = [p for p in fird_periods if p.start <= when_utc < p.end]
    assert len(active_fird) == len(expected_tl["firdaria"]["current"]) == 2
    for got, exp in zip(active_fird, expected_tl["firdaria"]["current"]):
        assert got.level == exp["level"]
        assert got.ruler == exp["ruler"]
        assert got.sub_ruler == exp["sub_ruler"]
        assert got.start.date().isoformat() == exp["start"]
        assert got.end.date().isoformat() == exp["end"]

    # Zodiacal releasing timeline + zr_at_date regression against docs/examples/fact-sheet.json
    for lot_name in ("Fortune", "Spirit"):
        exp_lot = expected_tl["zodiacal_releasing"][lot_name]
        tl = zodiacal_releasing(s.utc, lots[lot_name], max_level=3, end_dt=when_utc + dt.timedelta(days=365))
        assert tl.lot_sign == exp_lot["lot_sign"]
        assert tl.periods[1] and tl.periods[2] and tl.periods[3]

        snap = zr_at_date(s.utc, lots[lot_name], when_utc)
        assert snap.lot_sign == exp_lot["lot_sign"]
        for lv_exp in exp_lot["levels"]:
            p = getattr(snap, lv_exp["level"].lower())
            assert p is not None
            assert p.sign == lv_exp["sign"]
            assert p.ruler == lv_exp["ruler"]
            assert p.start.date().isoformat() == lv_exp["start"]
            assert p.end.date().isoformat() == lv_exp["end"]
            assert p.is_angular == lv_exp["angular_to_lot"]
            assert p.is_peak == lv_exp["peak"]
            assert p.is_loosing_bond == lv_exp["loosing_of_bond"]

    _assert_no_agpl_modules()


def test_facts_forecast_lunations_pure_mit() -> None:
    s = _make_chart("istanbul-1990", name="Example (1990, Istanbul)")

    f = build_facts(s, when="2026-12-06T12:00")
    assert f["time_lords"]["profection"]["lord_of_year"] == "Mercury"
    md = to_markdown(f)
    for heading in ("## Sect", "## Placements", "## House rulers", "## Time lords"):
        assert heading in md

    fc = forecast(s, "2026-07-15", "2027-07-15")
    assert fc.events
    assert fc.by_kind("profections") and fc.by_kind("firdaria") and fc.by_kind("releasing")
    assert fc.by_kind("returns") and fc.by_kind("lunations")
    assert fc.clusters()
    assert "##" in fc.to_markdown(min_score=2)

    ls = lunations(s, "2026-12-01", "2027-06-01")
    assert len(ls) >= 10
    assert "moon" in lunations_to_markdown(ls).lower()
    pl = progressed_lunation(s, "2026-12-06")
    assert "phase" in pl

    _assert_no_agpl_modules()


def test_fresh_process_imports_zero_agpl() -> None:
    code = """
import sys
import datetime as dt
from horoskopos import Subject
from horoskopos.traditional import Traditional
from horoskopos.timelords import firdaria, zodiacal_releasing, zr_at_date
from horoskopos.facts import build_facts, to_markdown
from horoskopos.forecast import forecast
from horoskopos.lunations import lunations

s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul")
s.positions(); s.houses(); s.angles()
t = Traditional(s); t.dignities(); lots = t.lots()
when = dt.datetime(2026, 12, 6, 9, 0, tzinfo=dt.timezone.utc)
firdaria(s.utc, t.is_day, end_dt=when)
zodiacal_releasing(s.utc, lots["Fortune"], max_level=2, end_dt=when)
zr_at_date(s.utc, lots["Fortune"], when)
md = to_markdown(build_facts(s, when="2026-12-06T12:00"))
assert "## Placements" in md
assert forecast(s, "2026-09-01", "2026-11-01").events
assert lunations(s, "2026-12-01", "2027-02-01")

assert "swisseph" not in sys.modules
assert "horoskopos._swe" not in sys.modules
assert not any(m == "horoskopos._vendor" or m.startswith("horoskopos._vendor.") for m in sys.modules)
"""
    subprocess.run([sys.executable, "-c", code], check=True)
