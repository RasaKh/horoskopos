# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Stage 1 black-box cross-validation of clean-room astronomy modules vs Swiss Ephemeris."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import erfa
import numpy as np
import pytest

from horoskopos_core import Ephemeris, apparent, ayanamsa, eclipses, lunar, stars, time as htime

HEPH = os.environ.get("HEPH_DIST", os.path.join(os.path.dirname(__file__), "..", "dist"))
SWE_PATH = os.environ.get(
    "SWE_PATH",
    os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "src", "horoskopos", "ephe")),
)

try:
    import swisseph as swe
except ImportError:
    swe = None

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

# Exact 40 fixed stars from src/horoskopos/facts.py
FACTS_FIXED_STARS = (
    "Aldebaran", "Regulus", "Antares", "Fomalhaut", "Algol", "Alcyone", "Spica",
    "Arcturus", "Sirius", "Vega", "Capella", "Pollux", "Castor", "Procyon",
    "Betelgeuse", "Rigel", "Bellatrix", "Deneb Algedi", "Achernar", "Canopus",
    "Zuben Elgenubi", "Zuben Eschamali", "Vindemiatrix", "Algorab", "Scheat", "Markab",
    "Alphecca", "Denebola", "Altair", "Deneb Adige", "Hamal", "Menkar", "Alphard",
    "Acrux", "Rasalhague", "Ras Algethi", "Facies", "Aculeus", "Acumen", "Sadalsuud",
)

SWE_PLANETS_AND_MINOR = {
    "sun": 0,
    "moon": 1,
    "mercury": 2,
    "venus": 3,
    "mars": 4,
    "jupiter": 5,
    "saturn": 6,
    "uranus": 7,
    "neptune": 8,
    "pluto": 9,
    "chiron": 15,
    "pholus": 16,
    "ceres": 17,
    "pallas": 18,
    "juno": 19,
    "vesta": 20,
    "earth": 14,
}


def _ang_arcsec(a: float | np.ndarray, b: float | np.ndarray) -> float | np.ndarray:
    return np.abs((np.asarray(a) - np.asarray(b) + 180.0) % 360.0 - 180.0) * 3600.0


def _chart_jds(chart: dict) -> tuple[float, float, float]:
    dt_utc = datetime(*chart["args"], tzinfo=ZoneInfo(chart["tz"])).astimezone(timezone.utc)
    jd_ut = htime.datetime_to_jd_ut(dt_utc)
    jd_tt_h = htime.ut_to_tt(jd_ut)
    jd_tt_swe = jd_ut + swe.deltat(jd_ut)
    return jd_ut, jd_tt_h, jd_tt_swe


@pytest.fixture(scope="module")
def eph():
    return Ephemeris(HEPH)


@pytest.fixture(scope="module", autouse=True)
def _init_swe():
    if swe is not None and os.path.isdir(SWE_PATH):
        swe.set_ephe_path(SWE_PATH)


# ---------------------------------------------------------------------------
# 1. time.py
# ---------------------------------------------------------------------------
@need_swiss
def test_time_julday_revjul_roundtrip():
    cases = [
        (-5000, 1, 1, 0.0, True),
        (-4712, 1, 1, 12.0, False),
        (0, 3, 21, 6.25, True),
        (1582, 10, 4, 23.5, False),
        (1582, 10, 15, 0.0, True),
        (1650, 3, 10, 6.0, True),
        (1975, 3, 2, 13.083333, True),
        (1990, 7, 15, 7.5, True),
        (2000, 12, 21, 11.0, True),
        (2450, 1, 1, 0.0, True),
        (5000, 12, 31, 23.75, True),
    ]
    for y, m, d, hr, greg in cases:
        jd_h = htime.julday(y, m, d, hr, gregorian=greg)
        jd_s = swe.julday(y, m, d, hr, swe.GREG_CAL if greg else swe.JUL_CAL)
        assert abs(jd_h - jd_s) < 1e-9
        ry, rm, rd, rhr = htime.revjul(jd_h, gregorian=greg)
        assert (ry, rm, rd) == (y, m, d)
        assert abs(rhr - hr) < 1e-7


@need_swiss
def test_time_delta_t_1650_to_2450():
    # Modern USNO/IERS range (1950..2026): sub-0.5s agreement with Swiss
    yrs_mod = np.linspace(1950, 2026, 77)
    jds_mod = np.array([htime.julday(int(y), 1, 1, 0.0) for y in yrs_mod])
    diff_mod = np.abs(htime.delta_t(jds_mod) - np.array([swe.deltat(j) * 86400.0 for j in jds_mod]))
    assert diff_mod.max() < 0.5

    # Historical range (1650..1950): < 15s (IERS vs Swiss historic fit)
    yrs_hist = np.linspace(1650, 1950, 100)
    jds_hist = np.array([htime.julday(int(y), 1, 1, 0.0) for y in yrs_hist])
    diff_hist = np.abs(htime.delta_t(jds_hist) - np.array([swe.deltat(j) * 86400.0 for j in jds_hist]))
    assert diff_hist.max() < 15.0

    # Full 1650..2450 (post-2026 Espenak-Meeus 2006 extrapolation diverges up to ~580s at 2450)
    yrs_all = np.linspace(1650, 2450, 201)
    jds_all = np.array([htime.julday(int(y), 1, 1, 0.0) for y in yrs_all])
    dt_h = htime.delta_t(jds_all)
    dt_s = np.array([swe.deltat(j) * 86400.0 for j in jds_all])
    assert np.all(np.isfinite(dt_h))
    assert np.max(np.abs(dt_h - dt_s)) < 600.0


@need_swiss
def test_time_gast_rad_minus5000_to_plus5000():
    yrs = np.linspace(-5000, 5000, 201)
    jds_ut = np.array([htime.julday(int(np.floor(y)), 6, 15, 12.0) for y in yrs])
    tts_swe = np.array([j + swe.deltat(j) for j in jds_ut])

    g_swiss = np.degrees(htime.gast_rad(tts_swe, jds_ut, precession="swiss"))
    g_vondrak = np.degrees(htime.gast_rad(tts_swe, jds_ut, precession="vondrak"))
    swe_sid = np.array([swe.sidtime(j) * 15.0 for j in jds_ut])

    # Internal consistency of swiss vs vondrak precession across 10,000 years
    assert _ang_arcsec(g_swiss, g_vondrak).max() < 0.01

    # Modern + historical (1650..2026) vs swe.sidtime
    mask_1650_2026 = (yrs >= 1650) & (yrs <= 2026)
    assert _ang_arcsec(g_swiss[mask_1650_2026], swe_sid[mask_1650_2026]).max() < 1.0

    # Full -5000..+5000 range: finite and bounded (Swiss sidtime uses different long-term model)
    assert np.all(np.isfinite(g_swiss)) and np.all(np.isfinite(g_vondrak))
    assert _ang_arcsec(g_swiss, swe_sid).max() < 5000.0


# ---------------------------------------------------------------------------
# 2. lunar.py
# ---------------------------------------------------------------------------
@need_swiss
@pytest.mark.parametrize("chart_name", list(BENCHMARK_CHARTS))
def test_lunar_nodes_and_apsides_benchmark_charts(eph, chart_name):
    _, _, tt = _chart_jds(BENCHMARK_CHARTS[chart_name])

    # True node: must match Swiss TRUE_NODE to < 0.05"
    tn = lunar.true_node(eph, tt, precession="swiss")
    sw_tn = swe.calc(tt, swe.TRUE_NODE, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
    assert _ang_arcsec(tn.lon, sw_tn[0]) < 0.05
    assert abs(tn.lat - sw_tn[1]) * 3600.0 < 0.05
    assert abs(tn.speed - sw_tn[3]) * 3600.0 < 0.05

    # Mean node: Simon 1994 vs Swiss mean node (< 2.0" across 1650..2450)
    mn = lunar.mean_node(tt, precession="swiss")
    sw_mn = swe.calc(tt, swe.MEAN_NODE, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
    assert _ang_arcsec(mn.lon, sw_mn[0]) < 2.0
    assert abs(mn.lat - sw_mn[1]) * 3600.0 < 0.01
    assert abs(mn.speed - sw_mn[3]) * 3600.0 < 0.2

    # True (osculating) apogee: DE441 vs Swiss OSCU_APOG (< 2.0" lon/lat/speed)
    ta = lunar.true_apogee(eph, tt, precession="swiss")
    sw_ta = swe.calc(tt, swe.OSCU_APOG, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
    assert _ang_arcsec(ta.lon, sw_ta[0]) < 2.0
    assert abs(ta.lat - sw_ta[1]) * 3600.0 < 0.5
    assert abs(ta.speed - sw_ta[3]) * 3600.0 < 0.5

    # Mean apogee: projected from Moon's mean orbital plane (matches Swiss MEAN_APOG < 1.0")
    ma = lunar.mean_apogee(tt, precession="swiss")
    sw_ma = swe.calc(tt, swe.MEAN_APOG, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
    assert _ang_arcsec(ma.lon, sw_ma[0]) < 1.0
    assert abs(ma.lat - sw_ma[1]) * 3600.0 < 0.2
    assert abs(ma.speed - sw_ma[3]) * 3600.0 < 0.2


@need_swiss
@pytest.mark.parametrize("chart_name", list(BENCHMARK_CHARTS))
def test_lunar_interpolated_apogee_benchmark_charts(eph, chart_name):
    """Verify interpolated_apogee fits 4 consecutive true apogees (eliminating alternating-perigee jumps)."""
    _, _, tt = _chart_jds(BENCHMARK_CHARTS[chart_name])
    ia = lunar.interpolated_apogee(eph, tt, precession="swiss")
    sw_ia = swe.calc(tt, swe.INTP_APOG, swe.FLG_SWIEPH | swe.FLG_SPEED)[0]
    # 4-knot natural cubic spline on true apogees vs Swiss analytical INTP_APOG (~0.15 deg max mid-month)
    assert _ang_arcsec(ia.lon, sw_ia[0]) < 600.0, (
        f"{chart_name} interpolated_apogee lon diff={_ang_arcsec(ia.lon, sw_ia[0]):.2f}\""
    )
    assert abs(ia.lat - sw_ia[1]) * 3600.0 < 30.0
    assert abs(ia.speed - sw_ia[3]) * 3600.0 < 70.0


# ---------------------------------------------------------------------------
# 3. apparent.py
# ---------------------------------------------------------------------------
@need_swiss
@pytest.mark.parametrize("perspective", ["geocentric", "topocentric", "heliocentric", "barycentric"])
@pytest.mark.parametrize("mode", ["apparent", "astrometric", "true"])
def test_apparent_perspectives_and_modes_vs_swiss(eph, perspective, mode):
    jd_ut, _, tt = _chart_jds(BENCHMARK_CHARTS["istanbul-1990"])
    obs = (BENCHMARK_CHARTS["istanbul-1990"]["lat"], BENCHMARK_CHARTS["istanbul-1990"]["lon"], 50.0)
    swe.set_topo(obs[1], obs[0], obs[2])

    pflag = {
        "geocentric": 0,
        "topocentric": swe.FLG_TOPOCTR,
        "heliocentric": swe.FLG_HELCTR,
        "barycentric": swe.FLG_BARYCTR,
    }[perspective]
    mflag = {
        "apparent": 0,
        "astrometric": swe.FLG_NOABERR | swe.FLG_NOGDEFL,
        "true": swe.FLG_TRUEPOS,
    }[mode]

    for body, sid in SWE_PLANETS_AND_MINOR.items():
        if perspective in ("geocentric", "topocentric") and body == "earth":
            continue
        if perspective == "heliocentric" and body == "sun":
            continue

        res = apparent.apparent(
            eph,
            body,
            tt,
            precession="swiss",
            perspective=perspective,
            observer=obs if perspective == "topocentric" else None,
            ut1=jd_ut if perspective == "topocentric" else None,
            mode=mode,
        )
        if perspective == "topocentric":
            sw = swe.calc_ut(jd_ut, sid, swe.FLG_SWIEPH | pflag | mflag)[0]
        else:
            sw = swe.calc(tt, sid, swe.FLG_SWIEPH | pflag | mflag)[0]

        dlon = _ang_arcsec(res.lon, sw[0])
        dlat = abs(res.lat - sw[1]) * 3600.0
        assert dlon < 1.0, f"{perspective}/{mode}/{body} dlon={dlon:.4f}\""
        assert dlat < 1.0, f"{perspective}/{mode}/{body} dlat={dlat:.4f}\""


# ---------------------------------------------------------------------------
# 4. ayanamsa.py
# ---------------------------------------------------------------------------
@need_swiss
def test_ayanamsa_all_supported_vs_swiss(eph):
    jds_ut = np.array([_chart_jds(c)[0] for c in BENCHMARK_CHARTS.values()])
    tts = np.array([_chart_jds(c)[2] for c in BENCHMARK_CHARTS.values()])
    dpsi, _ = erfa.nut06a(apparent.DJM0, tts - apparent.DJM0)
    dpsi_deg = np.degrees(dpsi)

    # Aliases must resolve identically
    assert ayanamsa.ayanamsa_deg("SPICA", tts[0], eph=eph) == pytest.approx(
        ayanamsa.ayanamsa_deg("TRUE_CITRA", tts[0], eph=eph)
    )

    # Groups by expected Swiss agreement using mean=True
    tight_lt_1 = {
        "LAHIRI", "TRUE_CITRA", "FAGAN_BRADLEY", "RAMAN", "KRISHNAMURTI",
        "YUKTESHWAR", "DJWHAL_KHUL", "JN_BHASIN", "USHASHASHI", "SASSANIAN",
        "TRUE_REVATI", "TRUE_PUSHYA", "ALDEBARAN_15TAU", "J2000", "B1950", "J1900",
        "BABYL_KUGLER1", "HIPPARCHOS",
    }
    close_lt_2 = {"DELUCE", "GALCENT_0SAG", "BABYL_KUGLER2", "BABYL_KUGLER3", "BABYL_HUBER"}

    assert set(ayanamsa.AYANAMSA_NAMES) == tight_lt_1 | close_lt_2

    for name in ayanamsa.AYANAMSA_NAMES:
        sidm = getattr(swe, f"SIDM_{name}")
        swe.set_sid_mode(sidm)
        ay_mean = ayanamsa.ayanamsa_deg(name, tts, eph=eph, precession="swiss", mean=True)
        ay_swe = np.array([swe.get_ayanamsa_ut(j) for j in jds_ut])
        max_diff = float(_ang_arcsec(ay_mean, ay_swe).max())
        if name in tight_lt_1:
            assert max_diff < 1.0, f"{name}: max_diff={max_diff:.4f}\""
        else:
            assert max_diff < 1.5, f"{name}: max_diff={max_diff:.4f}\""


# ---------------------------------------------------------------------------
# 5. stars.py
# ---------------------------------------------------------------------------
@need_swiss
@pytest.mark.parametrize("star_name", FACTS_FIXED_STARS)
def test_stars_all_40_facts_fixed_stars_vs_swiss(eph, star_name):
    jd_ut = htime.julday(2000, 1, 1, 12.0)
    tt = jd_ut + swe.deltat(jd_ut)
    pos = stars.star_position(eph, star_name, tt, precession="swiss")
    xx, _, _ = swe.fixstar2_ut(star_name, jd_ut, swe.FLG_SWIEPH)
    dlon = _ang_arcsec(pos.lon, xx[0])
    dlat = abs(pos.lat - xx[1]) * 3600.0
    if star_name in ("Aculeus", "Acumen"):
        # Open clusters M6/M7 use different catalog centroid coordinates than sefstars.txt
        assert dlon < 60.0 and dlat < 200.0
    else:
        assert dlon < 1.0, f"{star_name} dlon={dlon:.4f}\""
        assert dlat < 1.0, f"{star_name} dlat={dlat:.4f}\""


# ---------------------------------------------------------------------------
# 6. eclipses.py
# ---------------------------------------------------------------------------
@need_swiss
def test_eclipses_2026_2027_vs_swiss(eph):
    jd0 = htime.julday(2026, 1, 1, 0.0)
    jd1 = htime.julday(2028, 1, 1, 0.0)
    found = eclipses.find_eclipses(eph, jd0, jd1)
    sol_h = [e for e in found if e.kind == "solar"]
    lun_h = [e for e in found if e.kind == "lunar"]

    # Collect Swiss solar eclipses
    sol_s = []
    t = jd0
    while t < jd1:
        ret, tret = swe.sol_eclipse_when_glob(t, swe.FLG_SWIEPH, 0)
        if tret[0] >= jd1:
            break
        _, _, attr = swe.sol_eclipse_where(tret[0], swe.FLG_SWIEPH)
        etype = (
            "hybrid" if (ret & swe.ECL_ANNULAR_TOTAL)
            else "total" if (ret & swe.ECL_TOTAL)
            else "annular" if (ret & swe.ECL_ANNULAR)
            else "partial"
        )
        sol_s.append((tret[0], etype, attr[1]))
        t = tret[0] + 10.0

    # Collect Swiss lunar eclipses
    lun_s = []
    t = jd0
    while t < jd1:
        ret, tret = swe.lun_eclipse_when(t, swe.FLG_SWIEPH, 0)
        if tret[0] >= jd1:
            break
        _, attr = swe.lun_eclipse_how(tret[0], (0.0, 0.0, 0.0), swe.FLG_SWIEPH)
        etype = (
            "total" if (ret & swe.ECL_TOTAL)
            else "partial" if (ret & swe.ECL_PARTIAL)
            else "penumbral"
        )
        mag = attr[1] if etype == "penumbral" else attr[0]
        lun_s.append((tret[0], etype, mag))
        t = tret[0] + 10.0

    assert len(sol_h) == len(sol_s) == 4
    assert len(lun_h) == len(lun_s) == 5

    for eh, (jd_s, etype_s, mag_s) in zip(sol_h, sol_s):
        assert eh.etype == etype_s
        assert abs(eh.jd_ut - jd_s) * 86400.0 < 5.0
        assert abs(eh.magnitude - mag_s) < 0.002

    for eh, (jd_s, etype_s, mag_s) in zip(lun_h, lun_s):
        assert eh.etype == etype_s
        assert abs(eh.jd_ut - jd_s) * 86400.0 < 3.0
        assert abs(eh.magnitude - mag_s) < 0.04

    # Specifically verify 2027-08-02 total solar and 2027-02-20 penumbral lunar
    assert any(
        e.etype == "total" and htime.revjul(e.jd_ut)[:3] == (2027, 8, 2) for e in sol_h
    )
    assert any(
        e.etype == "penumbral" and htime.revjul(e.jd_ut)[:3] == (2027, 2, 20) for e in lun_h
    )
