# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Unit and black-box Swiss Ephemeris cross-validation tests for horoskopos_core.houses."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pytest

import horoskopos_core
from horoskopos_core import Ephemeris, apparent, time as htime
from horoskopos_core.houses import (
    HOUSE_SYSTEMS,
    HousesResult,
    PolarHousesError,
    angles,
    house_index,
    houses,
    houses_reversed,
)

HEPH = os.environ.get("HEPH_DIST", os.path.join(os.path.dirname(__file__), "..", "dist"))
SWE_PATH = os.environ.get(
    "SWE_PATH",
    os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src", "horoskopos", "ephe")),
)

try:
    import swisseph as swe
except ImportError:
    swe = None

need_dist = pytest.mark.skipif(not os.path.isdir(HEPH), reason="dist/ not built")
need_swiss = pytest.mark.skipif(
    swe is None or not (os.path.isdir(HEPH) and os.path.isdir(SWE_PATH)),
    reason="swisseph or ephemeris data not present",
)

BENCHMARK_CHARTS = {
    "istanbul-1990": dict(args=(1990, 7, 15, 10, 30), lat=41.0082, lon=28.9784, tz="Europe/Istanbul"),
    "sydney-1975": dict(args=(1975, 3, 2, 23, 5), lat=-33.8688, lon=151.2093, tz="Australia/Sydney"),
    "london-1650": dict(args=(1650, 3, 10, 6, 0), lat=51.5074, lon=-0.1278, tz="UTC"),
    "tabriz-2450": dict(args=(2450, 1, 1, 0, 0), lat=38.08, lon=46.29, tz="UTC"),
    "tromso-2000": dict(args=(2000, 12, 21, 12, 0), lat=69.6492, lon=18.9553, tz="Europe/Oslo"),
}

ALL_SYSTEMS = tuple(HOUSE_SYSTEMS.keys())
POLAR_FAILING_TROMSO = frozenset({"P", "K", "I", "i", "G"})


def _ang_arcsec(a: float | np.ndarray, b: float | np.ndarray) -> float | np.ndarray:
    return np.abs((np.asarray(a) - np.asarray(b) + 180.0) % 360.0 - 180.0) * 3600.0


def _chart_jds(chart: dict) -> tuple[float, float]:
    dt_utc = datetime(*chart["args"], tzinfo=ZoneInfo(chart["tz"])).astimezone(timezone.utc)
    jd_ut = htime.datetime_to_jd_ut(dt_utc)
    tt = jd_ut + swe.deltat(jd_ut) if swe is not None else float(htime.ut_to_tt(jd_ut))
    return jd_ut, tt


@pytest.fixture(scope="module")
def eph():
    return Ephemeris(HEPH)


@pytest.fixture(scope="module", autouse=True)
def _init_swe():
    if swe is not None and os.path.isdir(SWE_PATH):
        swe.set_ephe_path(SWE_PATH)


def test_exports_and_house_systems_dict():
    assert "houses" in horoskopos_core.__all__
    assert horoskopos_core.houses.HOUSE_SYSTEMS is HOUSE_SYSTEMS
    expected_codes = set("ABCDEFGHIJKLMNOPQRSTUVWXY") | {"i"}
    assert set(HOUSE_SYSTEMS) == expected_codes
    assert len(HOUSE_SYSTEMS) == 26


def test_validation_and_result_dataclass():
    tt = 2451545.0
    ut1 = tt - 63.8 / 86400.0
    res = houses(tt, ut1, 41.0, 29.0, "P")
    assert isinstance(res, HousesResult)
    assert res.system == "P"
    assert len(res.cusps) == 12
    assert res.angles == {
        "ASC": res.asc,
        "MC": res.mc,
        "ARMC": res.armc,
        "Vertex": res.vertex,
        "East Point": res.east_point,
        "DSC": res.dsc,
        "IC": res.ic,
    }
    assert _ang_arcsec(res.dsc, (res.asc + 180.0) % 360.0) < 1e-9
    assert _ang_arcsec(res.ic, (res.mc + 180.0) % 360.0) < 1e-9

    ang = angles(tt, ut1, 41.0, 29.0)
    assert ang == res.angles

    with pytest.raises(ValueError):
        houses(tt, ut1, 41.0, 29.0, "Z")
    with pytest.raises(ValueError):
        houses(tt, ut1, 41.0, 29.0, "P", polar_fallback="Z")
    with pytest.raises(ValueError):
        houses(tt, ut1, 91.0, 29.0, "P")
    with pytest.raises(ValueError):
        angles(float("nan"), ut1, 41.0, 29.0)


@need_swiss
@pytest.mark.parametrize("chart_name", list(BENCHMARK_CHARTS))
def test_angles_vs_swiss_all_charts(chart_name):
    ch = BENCHMARK_CHARTS[chart_name]
    jd_ut, tt = _chart_jds(ch)
    ang = angles(tt, jd_ut, ch["lat"], ch["lon"], precession="swiss")
    _, a_sw = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], b"O")

    tol = 0.01 if chart_name in ("istanbul-1990", "sydney-1975", "tromso-2000") else (0.5 if chart_name == "london-1650" else 20.0)
    assert _ang_arcsec(ang["ASC"], a_sw[0]) < tol
    assert _ang_arcsec(ang["MC"], a_sw[1]) < tol
    assert _ang_arcsec(ang["ARMC"], a_sw[2]) < tol
    assert _ang_arcsec(ang["Vertex"], a_sw[3]) < tol
    assert _ang_arcsec(ang["East Point"], a_sw[4]) < tol


@need_swiss
@pytest.mark.parametrize("chart_name", ["istanbul-1990", "sydney-1975", "london-1650", "tabriz-2450"])
@pytest.mark.parametrize("system", ALL_SYSTEMS)
def test_all_26_systems_non_polar_vs_swiss(eph, chart_name, system):
    ch = BENCHMARK_CHARTS[chart_name]
    jd_ut, tt = _chart_jds(ch)
    res = houses(tt, jd_ut, ch["lat"], ch["lon"], system, precession="swiss", eph=eph)
    sw_c, _ = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], system.encode())

    expected_len = 36 if system == "G" else 12
    assert len(res.cusps) == expected_len
    assert res.system == system

    diffs = _ang_arcsec(res.cusps, sw_c[1:])
    tol = 0.01 if chart_name in ("istanbul-1990", "sydney-1975") else (0.5 if chart_name == "london-1650" else 25.0)
    assert float(np.max(diffs)) < tol, f"{chart_name}/{system}: max={np.max(diffs):.4f}\""


@need_swiss
@pytest.mark.parametrize("system", ALL_SYSTEMS)
def test_tromso_polar_all_26_systems(eph, system):
    ch = BENCHMARK_CHARTS["tromso-2000"]
    jd_ut, tt = _chart_jds(ch)

    if system in POLAR_FAILING_TROMSO:
        with pytest.raises(PolarHousesError):
            houses(tt, jd_ut, ch["lat"], ch["lon"], system, precession="swiss", eph=eph)
        fb = houses(
            tt, jd_ut, ch["lat"], ch["lon"], system, precession="swiss", eph=eph, polar_fallback="O"
        )
        assert fb.system == "O"
        assert len(fb.cusps) == 12
        sw_o, _ = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], b"O")
        assert float(np.max(_ang_arcsec(fb.cusps, sw_o[1:]))) < 0.01
    else:
        res = houses(tt, jd_ut, ch["lat"], ch["lon"], system, precession="swiss", eph=eph)
        sw_c, _ = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], system.encode())
        assert res.system == system
        assert float(np.max(_ang_arcsec(res.cusps, sw_c[1:]))) < 0.01


@need_swiss
def test_tromso_reversed_campanus_and_house_index(eph):
    ch = BENCHMARK_CHARTS["tromso-2000"]
    jd_ut, tt = _chart_jds(ch)

    camp = houses(tt, jd_ut, ch["lat"], ch["lon"], "C", precession="swiss", eph=eph)
    assert houses_reversed(camp.cusps) is True

    sun_lon = float(apparent.apparent(eph, "sun", tt, precession="swiss").lon)
    assert house_index(sun_lon, camp.cusps) == 5

    # Non-monotonic polar Topocentric (T) houses must assign every longitude cleanly in 1..12
    topo = houses(tt, jd_ut, ch["lat"], ch["lon"], "T", precession="swiss", eph=eph)
    assert houses_reversed(topo.cusps) is True
    for deg in range(360):
        idx = house_index(float(deg), topo.cusps)
        assert 1 <= idx <= 12


@need_swiss
def test_gauquelin_36_sectors_and_house_index(eph):
    ch = BENCHMARK_CHARTS["istanbul-1990"]
    jd_ut, tt = _chart_jds(ch)
    gauq = houses(tt, jd_ut, ch["lat"], ch["lon"], "G", precession="swiss", eph=eph)
    assert len(gauq.cusps) == 36
    assert houses_reversed(gauq.cusps) is True
    assert house_index(gauq.asc, gauq.cusps) == 1
    assert house_index(gauq.mc, gauq.cusps) == 10
    assert house_index(gauq.dsc, gauq.cusps) == 19
    assert house_index(gauq.ic, gauq.cusps) == 28
    for i, cusp in enumerate(gauq.cusps):
        assert house_index(cusp, gauq.cusps) == i + 1
    for deg in range(360):
        idx = house_index(float(deg), gauq.cusps)
        assert 1 <= idx <= 36


def test_house_index_edge_cases():
    # Forward cusps with exact boundaries and >180-deg single house
    forward = tuple(float(k * 30) for k in range(12))
    assert houses_reversed(forward) is False
    for i in range(12):
        assert house_index(i * 30.0, forward) == i + 1
        assert house_index(i * 30.0 + 15.0, forward) == i + 1

    skewed = (0.0, 200.0, 210.0, 225.0, 240.0, 255.0, 270.0, 285.0, 300.0, 315.0, 330.0, 345.0)
    assert houses_reversed(skewed) is False
    assert house_index(190.0, skewed) == 1
    assert house_index(205.0, skewed) == 2

    # Collapsed cusps at 0.0: cusp boundary prefers first non-zero-width house
    collapsed = (0.0, 0.0, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0, 210.0, 240.0, 270.0, 300.0)
    assert house_index(0.0, collapsed) == 2


@need_swiss
@pytest.mark.parametrize("ayan_name,sidm", [("LAHIRI", swe.SIDM_LAHIRI if swe else 1), ("TRUE_CITRA", swe.SIDM_TRUE_CITRA if swe else 27)])
def test_sidereal_houses_and_angles_vs_swiss(eph, ayan_name, sidm):
    ch = BENCHMARK_CHARTS["istanbul-1990"]
    jd_ut, tt = _chart_jds(ch)
    swe.set_sid_mode(sidm)

    ang_sid = angles(tt, jd_ut, ch["lat"], ch["lon"], precession="swiss", ayanamsa=ayan_name, eph=eph)
    _, sw_a = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], b"P", swe.FLG_SIDEREAL)
    tol = 0.25 if ayan_name == "LAHIRI" else 0.01
    assert _ang_arcsec(ang_sid["ASC"], sw_a[0]) < tol
    assert _ang_arcsec(ang_sid["MC"], sw_a[1]) < tol
    assert _ang_arcsec(ang_sid["ARMC"], sw_a[2]) < 0.01
    assert _ang_arcsec(ang_sid["Vertex"], sw_a[3]) < tol
    assert _ang_arcsec(ang_sid["East Point"], sw_a[4]) < tol

    for sys_code in ("P", "G", "W", "N", "O", "C"):
        res = houses(
            tt, jd_ut, ch["lat"], ch["lon"], sys_code, precession="swiss", ayanamsa=ayan_name, eph=eph
        )
        sw_c, _ = swe.houses_ex(jd_ut, ch["lat"], ch["lon"], sys_code.encode(), swe.FLG_SIDEREAL)
        assert float(np.max(_ang_arcsec(res.cusps, sw_c[1:]))) < tol


@need_dist
def test_sunshine_without_eph_and_edge_latitudes(eph):
    ch = BENCHMARK_CHARTS["istanbul-1990"]
    jd_ut, tt = _chart_jds(ch)

    for code in ("I", "i"):
        with_eph = houses(tt, jd_ut, ch["lat"], ch["lon"], code, eph=eph)
        no_eph = houses(tt, jd_ut, ch["lat"], ch["lon"], code, eph=None)
        assert float(np.max(_ang_arcsec(with_eph.cusps, no_eph.cusps))) < 0.05

    # Equator (0 deg), Tropics (-20 deg, Vertex western check), near polar circle (66.5 deg), poles (+-90 deg)
    for lat in (0.0, -20.0, 66.5):
        for code in ("P", "G", "Y", "H", "J", "C", "R", "T", "U"):
            res = houses(tt, jd_ut, lat, ch["lon"], code, eph=eph)
            assert all(0.0 <= c < 360.0 for c in res.cusps)

    for lat in (90.0, -90.0):
        for code in ("D", "M", "N", "X", "O", "S", "L", "Q", "A", "E", "V", "W"):
            res = houses(tt, jd_ut, lat, ch["lon"], code, eph=eph)
            assert len(res.cusps) == 12
        for code in ("P", "G", "K", "I", "i"):
            with pytest.raises(PolarHousesError):
                houses(tt, jd_ut, lat, ch["lon"], code, eph=eph)
