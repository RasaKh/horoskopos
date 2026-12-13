"""Apparent positions & speeds: standalone unit tests (ERFA + dist/) plus
optional Swiss Ephemeris cross-checks when pyswisseph and its files exist."""
import os

import numpy as np
import pytest

from horoskopos_core import Ephemeris
from horoskopos_core.apparent import apparent, longitude_speed

HEPH = os.environ.get("HEPH_DIST", os.path.join(os.path.dirname(__file__), "..", "dist"))
SWE_PATH = os.environ.get("SWE_PATH", "")
need_dist = pytest.mark.skipif(not os.path.isdir(HEPH), reason="dist/ not built")

try:
    import swisseph as swe
except ImportError:
    swe = None

need_swiss = pytest.mark.skipif(
    swe is None or not (os.path.isdir(HEPH) and os.path.isdir(SWE_PATH)),
    reason="swisseph or data not present",
)
BODIES = {"sun": 0, "moon": 1, "mercury": 2, "venus": 3, "mars": 4, "jupiter": 5,
          "saturn": 6, "uranus": 7, "neptune": 8, "pluto": 9}


@need_dist
def test_apparent_models_and_flags():
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    tt = 2460000.5
    base = apparent(eph, "mars", tt)
    for prec in ("vondrak", "swiss", "iau2006"):
        for nut in ("2000a", "2000b"):
            res = apparent(eph, "mars", tt, precession=prec, nutation=nut)
            assert 0.0 <= res.lon < 360.0 and -90.0 <= res.lat <= 90.0
            assert abs((res.lon - base.lon + 180) % 360 - 180) * 3600 < 2.0
    geom = apparent(eph, "mars", tt, deflection=False, aberration=False, light_time=False)
    assert np.isfinite([geom.lon, geom.lat, geom.dist, geom.ra, geom.dec]).all()
    with pytest.raises(ValueError):
        apparent(eph, "earth", tt)
    with pytest.raises(ValueError):
        apparent(eph, "mars", tt, precession="bad")
    with pytest.raises(ValueError):
        apparent(eph, "mars", tt, nutation="bad")


@need_dist
def test_longitude_speed_shapes_and_coverage_edge():
    eph = Ephemeris(os.path.join(HEPH, "planets-lite_1500_2500.heph"))
    s_scalar = longitude_speed(eph, "mars", 2460000.5)
    s_one = longitude_speed(eph, "mars", np.array([2460000.5]))
    s_two = longitude_speed(eph, "mars", np.array([2460000.5, 2460010.5]))
    assert np.ndim(s_scalar) == 0
    assert isinstance(s_one, np.ndarray) and s_one.shape == (1,)
    assert isinstance(s_two, np.ndarray) and s_two.shape == (2,)
    assert s_one[0] == pytest.approx(s_scalar)
    (_, hi), = eph.coverage("mars")
    sp_edge = longitude_speed(eph, "mars", hi - 1e-3)
    assert np.isfinite(sp_edge)


def _swiss_batch(tt, sid):
    swe.set_ephe_path(SWE_PATH)
    return np.array([swe.calc(t, sid, swe.FLG_SWIEPH | swe.FLG_SPEED)[0] for t in tt])


@need_swiss
@pytest.mark.parametrize("body", BODIES)
def test_longitude_matches_swiss_modern(body):
    eph = Ephemeris(HEPH)
    tt = np.random.default_rng(1).uniform(2378496.5, 2524593.5, 300)
    a = apparent(eph, body, tt, precession="swiss")
    sun = apparent(eph, "sun", tt, precession="swiss")
    s = _swiss_batch(tt, BODIES[body])
    dl = np.abs((a.lon - s[:, 0] + 180) % 360 - 180) * 3600
    cos_e = np.clip(np.cos(np.radians(a.lat)) * np.cos(np.radians(a.lon - sun.lon)), -1.0, 1.0)
    elong = np.degrees(np.arccos(cos_e))
    ok = elong > 0.3 if body != "sun" else np.ones_like(dl, bool)
    assert dl[ok].max() < 0.02
    assert np.abs(a.lat - s[:, 1])[ok].max() * 3600 < 0.02


@need_swiss
def test_speed_matches_swiss():
    eph = Ephemeris(HEPH)
    swe.set_ephe_path(SWE_PATH)
    for body, sid in BODIES.items():
        sp = longitude_speed(eph, body, 2460000.5, precession="swiss")
        assert abs(sp - swe.calc(2460000.5, sid, swe.FLG_SWIEPH | swe.FLG_SPEED)[0][3]) < (
            2e-4 if body == "moon" else 2e-5
        ), body
