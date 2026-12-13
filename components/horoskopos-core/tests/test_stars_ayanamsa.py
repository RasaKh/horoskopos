# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Unit tests for stars, ayanamsa, and extended apparent() perspectives/modes."""
from __future__ import annotations

import os
import sys
import types

import erfa
import numpy as np
import pytest

import horoskopos_core
from horoskopos_core import Ephemeris
from horoskopos_core.apparent import DJM0, apparent, longitude_speed
from horoskopos_core.ayanamsa import AYANAMSA_NAMES, ayanamsa_deg
from horoskopos_core.stars import FIXED_STAR_NAMES, STAR_CATALOG, resolve_star, star_position

HEPH = os.environ.get("HEPH_DIST", os.path.join(os.path.dirname(__file__), "..", "dist"))
need_dist = pytest.mark.skipif(not os.path.isdir(HEPH), reason="dist/ not built")


def _dpsi_deg(tt: float, nutation: str = "2000a") -> float:
    d1, d2 = DJM0, tt - DJM0
    dpsi, _ = erfa.nut06a(d1, d2) if nutation == "2000a" else erfa.nut00b(d1, d2)
    return float(np.degrees(dpsi))


def test_lazy_module_exports():
    for name in ("apparent", "ayanamsa", "eclipses", "lunar", "stars", "time", "vedic"):
        assert name in horoskopos_core.__all__
    assert horoskopos_core.stars.STAR_CATALOG is STAR_CATALOG
    assert horoskopos_core.ayanamsa.AYANAMSA_NAMES is AYANAMSA_NAMES


def test_star_catalog_and_aliases():
    assert len(FIXED_STAR_NAMES) == 40
    assert len(STAR_CATALOG) == 43
    for anchor in ("Spica", "Revati", "Pushya", "Aldebaran", "Galactic Center"):
        assert anchor in STAR_CATALOG

    aliases = [
        ("Deneb Adige", "Deneb"),
        ("Deneb Adige", "deneb"),
        ("Zuben Elgenubi", "Zubenelgenubi"),
        ("Zuben Eschamali", "Zubeneschamali"),
        ("Facies", "M22"),
        ("Facies", "m 22"),
        ("Aculeus", "M6"),
        ("Acumen", "M7"),
        ("Galactic Center", "Sgr A*"),
        ("Revati", "zeta Psc A"),
        ("Pushya", "delta Cnc"),
        ("Spica", "HIP 65474"),
    ]
    for expected, alias in aliases:
        canon, entry = resolve_star(alias)
        assert canon == expected
        assert np.isfinite(entry["ra_deg"]) and np.isfinite(entry["dec_deg"])

    with pytest.raises(ValueError):
        resolve_star("Nonexistent Star XYZ")


@need_dist
def test_star_position_and_anchor_ayanamsas():
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    tt = 2451545.0
    spica = star_position(eph, "Spica", tt)
    assert np.ndim(spica.lon) == 0
    assert np.isinf(spica.dist)
    assert 203.0 < spica.lon < 204.5

    tt_arr = np.array([2451545.0, 2460000.5])
    deneb = star_position(eph, "deneb", tt_arr)
    deneb_full = star_position(eph, "Deneb Adige", tt_arr)
    assert deneb.lon.shape == (2,)
    np.testing.assert_allclose(deneb.lon, deneb_full.lon)

    # Star-anchored ayanamsas must hit their exact defined sidereal longitudes at tt
    anchors = [
        ("Spica", "TRUE_CITRA", 180.0),
        ("Spica", "spica", 180.0),
        ("Revati", "TRUE_REVATI", 359.0 + 50.0 / 60.0),
        ("Pushya", "TRUE_PUSHYA", 106.0),
        ("Galactic Center", "GALCENT_0SAG", 240.0),
    ]
    for star, ayan_name, target in anchors:
        pos = star_position(eph, star, tt, ayanamsa=ayan_name)
        diff = ((pos.lon - target + 180.0) % 360.0) - 180.0
        assert abs(diff) < 1e-11, (star, ayan_name, pos.lon, target)

    # ALDEBARAN_15TAU is fixed-epoch at -100-01-01 Julian (1684532.5): mean offset == -4d26m28.52s
    assert abs(ayanamsa_deg("ALDEBARAN_15TAU", 1684532.5, mean=True) + (4.0 + 26.0 / 60.0 + 28.52 / 3600.0)) * 3600.0 < 1e-8
    ald_j2000 = star_position(eph, "Aldebaran", tt, ayanamsa="ALDEBARAN_15TAU")
    assert 45.0 < ald_j2000.lon < 45.1


def test_ayanamsa_published_epochs_and_nutation_cancellation():
    assert len(AYANAMSA_NAMES) == 23

    # J2000, B1950, J1900 must have zero mean offset at their defining epochs
    for name, jd0 in (("J2000", 2451545.0), ("B1950", 2433282.42345905), ("J1900", 2415020.0)):
        mean_val = ayanamsa_deg(name, jd0, mean=True)
        assert abs(mean_val) < 1e-11, (name, mean_val)
        assert abs((ayanamsa_deg(name, jd0) - _dpsi_deg(jd0)) - mean_val) * 3600.0 < 1e-5

    # Lahiri: 23d15'00.658" at true equinox of 1956-03-21 (2435553.5) -> 23d51'25.39" mean at J2000.0
    lahiri_1956_true = ayanamsa_deg("LAHIRI", 2435553.5)
    assert abs(lahiri_1956_true - (23.0 + 15.0 / 60.0 + 0.658 / 3600.0)) * 3600.0 < 1e-8
    lahiri_j2000_mean = ayanamsa_deg("lahiri", 2451545.0, precession="iau2006", mean=True)
    assert abs(lahiri_j2000_mean - (23.0 + 51.0 / 60.0 + 25.39 / 3600.0)) * 3600.0 < 0.01

    # Fagan-Bradley: 24d02'31.36" at B1950.0 -> 24d44'25.49" mean at J2000.0
    fb_j2000_mean = ayanamsa_deg("fagan-bradley", 2451545.0, precession="iau2006", mean=True)
    assert abs(fb_j2000_mean - (24.0 + 44.0 / 60.0 + 25.49 / 3600.0)) * 3600.0 < 0.01

    # Huber (1958): -4d28' at -100-01-01 Julian (1684532.5)
    huber_m100_mean = ayanamsa_deg("huber", 1684532.5, mean=True)
    assert abs(huber_m100_mean - (-(4.0 + 28.0 / 60.0))) * 3600.0 < 1e-8

    # All 19 precession-based ayanamsas work without eph (scalar & array)
    tt_arr = np.array([2415020.0, 2451545.0, 2460000.5])
    for name in AYANAMSA_NAMES:
        if name in ("TRUE_CITRA", "GALCENT_0SAG", "TRUE_REVATI", "TRUE_PUSHYA"):
            with pytest.raises(ValueError):
                ayanamsa_deg(name, 2451545.0)
        else:
            s = ayanamsa_deg(name, 2451545.0)
            a = ayanamsa_deg(name, tt_arr)
            assert isinstance(s, float)
            assert isinstance(a, np.ndarray) and a.shape == (3,)
            assert a[1] == pytest.approx(s)

    with pytest.raises(ValueError):
        ayanamsa_deg("UNKNOWN_AYANAMSA", 2451545.0)


@need_dist
def test_ayanamsa_sidereal_nutation_cancellation_and_apparent_wiring():
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    tt = 2460000.5
    # Sidereal longitude under 2000a vs 2000b must match (nutation cancels;
    # Lahiri's 1956 true-equinox anchor differs by ~0.0012" between 2000a and 2000b)
    for ayan_name in ("LAHIRI", "RAMAN", "kp", "FAGAN_BRADLEY"):
        s_a = apparent(eph, "sun", tt, nutation="2000a", ayanamsa=ayan_name).lon
        s_b = apparent(eph, "sun", tt, nutation="2000b", ayanamsa=ayan_name).lon
        assert abs(((s_a - s_b + 180.0) % 360.0) - 180.0) * 3600.0 < 5e-3

    # Verify mean=True works for both epoch-based and star-anchored ayanamsas
    for name in AYANAMSA_NAMES:
        val_true = ayanamsa_deg(name, tt, eph=eph)
        val_mean = ayanamsa_deg(name, tt, eph=eph, mean=True)
        assert np.isfinite(val_true) and np.isfinite(val_mean)
        assert abs(((val_true - val_mean - _dpsi_deg(tt) + 180.0) % 360.0) - 180.0) * 3600.0 < 0.01

    # Backward-compatible spica / true_chitra aliases + all star-anchored ayanamsas
    for alias in ("spica", "true_chitra", "TRUE_CITRA"):
        res = apparent(eph, "mars", tt, ayanamsa=alias)
        assert 0.0 <= res.lon < 360.0
    for name in AYANAMSA_NAMES:
        val = ayanamsa_deg(name, tt, eph=eph)
        assert np.isfinite(val)


@need_dist
def test_apparent_modes_and_heliocentric_barycentric():
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    tt = np.array([2451545.0, 2460000.5])

    astro = apparent(eph, "mars", tt, mode="astrometric")
    astro_ref = apparent(eph, "mars", tt, light_time=True, deflection=False, aberration=False)
    np.testing.assert_allclose(astro.lon, astro_ref.lon)
    np.testing.assert_allclose(astro.lat, astro_ref.lat)
    np.testing.assert_allclose(astro.dist, astro_ref.dist)

    true_pos = apparent(eph, "mars", tt, mode="true")
    true_ref = apparent(eph, "mars", tt, light_time=False, deflection=False, aberration=False)
    np.testing.assert_allclose(true_pos.lon, true_ref.lon)
    np.testing.assert_allclose(true_pos.lat, true_ref.lat)
    np.testing.assert_allclose(true_pos.dist, true_ref.dist)

    # Heliocentric Earth = opposite of geocentric Sun (in mode="true", exact 180 deg)
    helio_earth_true = apparent(eph, "earth", tt, perspective="heliocentric", mode="true")
    geo_sun_true = apparent(eph, "sun", tt, perspective="geocentric", mode="true")
    dl = ((helio_earth_true.lon - (geo_sun_true.lon + 180.0) + 180.0) % 360.0) - 180.0
    np.testing.assert_allclose(dl, 0.0, atol=1e-11)
    np.testing.assert_allclose(helio_earth_true.lat, -geo_sun_true.lat, atol=1e-11)

    with pytest.raises(ValueError):
        apparent(eph, "sun", tt[0], perspective="heliocentric")
    with pytest.raises(ValueError):
        apparent(eph, "earth", tt[0], perspective="geocentric")
    with pytest.raises(ValueError):
        apparent(eph, "mars", tt[0], perspective="bad")
    with pytest.raises(ValueError):
        apparent(eph, "mars", tt[0], mode="bad")

    # Barycentric allows both Earth and Sun
    bary_earth = apparent(eph, "earth", tt, perspective="barycentric")
    bary_sun = apparent(eph, "sun", tt, perspective="barycentric")
    assert np.all(np.isfinite(bary_earth.lon)) and np.all(np.isfinite(bary_sun.lon))

    # longitude_speed for heliocentric and barycentric
    sp_helio = longitude_speed(eph, "earth", tt[1], perspective="heliocentric")
    sp_bary = longitude_speed(eph, "sun", tt[1], perspective="barycentric")
    assert 0.9 < sp_helio < 1.1
    assert np.isfinite(sp_bary)


@need_dist
def test_apparent_topocentric(monkeypatch):
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    tt = 2460000.5
    ut1 = tt - 69.2 / 86400.0
    obs = (51.4769, 0.0, 45.0)  # Greenwich

    # Provide a clean stub for horoskopos_core.time if sibling module is not on disk yet
    if "horoskopos_core.time" not in sys.modules:
        try:
            import importlib
            importlib.import_module("horoskopos_core.time")
        except ImportError:
            stub = types.ModuleType("horoskopos_core.time")
            stub.tt_to_ut = lambda t: np.asarray(t, float) - 69.2 / 86400.0
            stub.gast_rad = lambda t, u, **_kw: erfa.gst06a(
                DJM0, np.asarray(u, float) - DJM0, DJM0, np.asarray(t, float) - DJM0
            )
            monkeypatch.setitem(sys.modules, "horoskopos_core.time", stub)
            monkeypatch.setattr(horoskopos_core, "time", stub, raising=False)

    ut1 = float(sys.modules["horoskopos_core.time"].tt_to_ut(tt))

    geo = apparent(eph, "moon", tt)
    topo_explicit = apparent(eph, "moon", tt, perspective="topocentric", observer=obs, ut1=ut1)
    topo_auto = apparent(eph, "moon", tt, perspective="topocentric", observer=obs)
    assert topo_explicit.lon == pytest.approx(topo_auto.lon, abs=1e-9)

    # Lunar horizontal/diurnal parallax is ~0.1..1.0 deg depending on altitude
    dl = abs(((topo_explicit.lon - geo.lon + 180.0) % 360.0) - 180.0)
    db = abs(topo_explicit.lat - geo.lat)
    assert 0.05 < np.hypot(dl, db) < 1.2

    # Vectorized topocentric + speed
    tt_arr = np.array([tt, tt + 0.25])
    topo_arr = apparent(eph, "moon", tt_arr, perspective="topocentric", observer=obs, ut1=tt_arr - 69.2 / 86400.0)
    assert topo_arr.lon.shape == (2,)
    sp_topo = longitude_speed(eph, "moon", tt, perspective="topocentric", observer=obs, ut1=ut1)
    assert 8.0 < sp_topo < 17.0

    with pytest.raises(ValueError):
        apparent(eph, "moon", tt, perspective="topocentric")
    with pytest.raises(ValueError):
        apparent(eph, "earth", tt, perspective="topocentric", observer=obs)
    with pytest.raises(ValueError):
        apparent(eph, "moon", tt, perspective="topocentric", observer=(95.0, 0.0, 0.0))
