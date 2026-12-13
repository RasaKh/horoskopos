# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Pure-MIT regression suite for horoskopos Subject, capabilities, houses, ayanamsas, and modes."""

from __future__ import annotations

import warnings

import pytest

from horoskopos import (
    CAPABILITIES,
    HOUSE_SYSTEMS,
    PolarHousesError,
    Position,
    Settings,
    Subject,
    capabilities,
)

warnings.filterwarnings("ignore")

CHARTS = {
    "istanbul-1990": dict(args=(1990, 7, 15, 10, 30), lat=41.0082, lon=28.9784, tz="Europe/Istanbul"),
    "sydney-1975": dict(args=(1975, 3, 2, 23, 5), lat=-33.8688, lon=151.2093, tz="Australia/Sydney"),
    "london-1650": dict(args=(1650, 3, 10, 6, 0), lat=51.5074, lon=-0.1278, tz="UTC"),
    "tabriz-2450": dict(args=(2450, 1, 1, 0, 0), lat=38.08, lon=46.29, tz="UTC"),
    "tromso-2000": dict(args=(2000, 12, 21, 12, 0), lat=69.6492, lon=18.9553, tz="Europe/Oslo"),
}


def subj(name: str, **kw) -> Subject:
    c = CHARTS[name]
    return Subject(*c["args"], lat=c["lat"], lon=c["lon"], tz=c["tz"], **kw)


def _ang_diff(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


# ------------------------------------------------------------------ capabilities & exports
def test_capability_registry_resolves() -> None:
    assert len(CAPABILITIES) >= 20
    for cap in CAPABILITIES:
        assert cap.canonical in cap.impls
        assert cap.resolve() is not None
        for engine in cap.impls:
            assert cap.resolve(engine) is not None
    assert capabilities("events")
    assert capabilities("predictive")
    assert capabilities("vedic")


def test_top_level_exports_and_settings() -> None:
    assert len(HOUSE_SYSTEMS) == 26
    assert Settings().house_system == "P"
    s = subj("istanbul-1990")
    pos = s.positions()
    assert isinstance(pos["Sun"], Position)
    assert not hasattr(s, "kerykeion")
    assert not hasattr(s, "stellium")
    assert not hasattr(s, "immanuel")


# ------------------------------------------------------------------ benchmark charts
@pytest.mark.parametrize("name", list(CHARTS))
def test_benchmark_charts(name: str) -> None:
    kw = {"polar_fallback": "O"} if name == "tromso-2000" else {}
    s = subj(name, **kw)
    pos = s.positions()
    assert len(pos) == 19
    for body in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
                 "Uranus", "Neptune", "Pluto", "North Node", "South Node", "Lilith",
                 "Chiron", "Ceres", "Pallas", "Juno", "Vesta", "Pholus"):
        p = pos[body]
        assert 0.0 <= p.lon < 360.0
        assert -90.0 <= p.lat <= 90.0
        assert p.distance > 0.0
        assert p.retrograde == (p.speed < 0.0)
    cusps = s.houses()
    assert len(cusps) == 12
    angles = s.angles()
    assert {"ASC", "MC", "DSC", "IC", "Vertex", "East Point", "ARMC"}.issubset(angles)
    assert _ang_diff((angles["ASC"] + 180.0) % 360.0, angles["DSC"]) < 1e-9
    assert _ang_diff((angles["MC"] + 180.0) % 360.0, angles["IC"]) < 1e-9


# ------------------------------------------------------------------ all 26 house systems + polar
@pytest.mark.parametrize("hs", list(HOUSE_SYSTEMS))
@pytest.mark.parametrize("name", ["istanbul-1990", "sydney-1975", "tromso-2000"])
def test_all_26_house_systems(name: str, hs: str) -> None:
    s = subj(name, house_system=hs)
    if name == "tromso-2000" and hs in ("P", "K", "I", "i", "G"):
        with pytest.raises(PolarHousesError):
            s.houses()
        return
    cusps = s.houses()
    assert len(cusps) == (36 if hs == "G" else 12)
    assert all(0.0 <= c < 360.0 for c in cusps)
    if hs != "G":
        placements = s.house_placements()
        assert all(1 <= h <= 12 for h in placements.values())


def test_planet_on_first_houses() -> None:
    s = subj("istanbul-1990", house_system="Sun on first")
    cusps = s.houses()
    sun_lon = s.positions()["Sun"].lon
    assert len(cusps) == 12
    assert _ang_diff(cusps[0], sun_lon) < 1e-9
    assert s.house_placements()["Sun"] == 1
    assert s.effective_house_system == "Sun on first"


def test_polar_reversed_campanus_and_fallback() -> None:
    s = subj("tromso-2000", house_system="C")
    assert s.houses_reversed()
    cusps = s.houses()
    mc = s.angles()["MC"]
    assert _ang_diff(cusps[9], mc) < 1e-6
    assert s.house_placements()["Sun"] == 5

    for hs in ("P", "K", "I", "i", "G"):
        with pytest.raises(PolarHousesError):
            subj("tromso-2000", house_system=hs).houses()

    fb = subj("tromso-2000", house_system="P", polar_fallback="O")
    assert len(fb.houses()) == 12
    assert fb.effective_house_system == "O"
    assert fb.house_system_used == "O"


# ------------------------------------------------------------------ sidereal ayanamsas
@pytest.mark.parametrize("ayanamsa", ["LAHIRI", "TRUE_CITRA", "FAGAN_BRADLEY", "RAMAN", "KRISHNAMURTI"])
def test_sidereal_ayanamsas(ayanamsa: str) -> None:
    trop = subj("istanbul-1990")
    sid = subj("istanbul-1990", zodiac="sidereal", ayanamsa=ayanamsa)
    diff = (trop.positions()["Sun"].lon - sid.positions()["Sun"].lon) % 360.0
    assert 20.0 < diff < 26.0
    cusp_diff = (trop.houses()[0] - sid.houses()[0]) % 360.0
    assert abs(cusp_diff - diff) < 1e-6


# ------------------------------------------------------------------ perspectives, modes, nodes, lilith
@pytest.mark.parametrize("perspective", ["geocentric", "topocentric", "heliocentric", "barycentric"])
def test_perspectives(perspective: str) -> None:
    s = subj("istanbul-1990", perspective=perspective, altitude_m=150.0)
    pos = s.positions()
    if perspective == "heliocentric":
        assert "Sun" not in pos and "North Node" not in pos and "Lilith" not in pos
        assert "Mars" in pos and "Pluto" in pos
    else:
        assert "Sun" in pos and "Moon" in pos and "Mars" in pos
    if perspective == "topocentric":
        geo = subj("istanbul-1990", perspective="geocentric").positions()
        # Moon has strong diurnal parallax (~up to 1 deg)
        assert _ang_diff(pos["Moon"].lon, geo["Moon"].lon) > 0.01


@pytest.mark.parametrize("position", ["apparent", "astrometric", "true"])
def test_position_modes(position: str) -> None:
    app = subj("istanbul-1990", position="apparent").positions()
    s = subj("istanbul-1990", position=position)
    pos = s.positions()
    assert len(pos) == 19
    if position != "apparent":
        # Aberration + nutation shift Sun by ~20" (~0.005 deg)
        assert _ang_diff(pos["Sun"].lon, app["Sun"].lon) > 1e-4


@pytest.mark.parametrize("node", ["true", "mean"])
@pytest.mark.parametrize("lilith", ["mean", "true", "interpolated"])
def test_nodes_and_lilith(node: str, lilith: str) -> None:
    s = subj("istanbul-1990", node=node, lilith=lilith)
    pos = s.positions()
    nn, sn = pos["North Node"], pos["South Node"]
    assert _ang_diff((nn.lon + 180.0) % 360.0, sn.lon) < 1e-9
    assert abs(nn.lat + sn.lat) < 1e-9
    assert 0.0 <= pos["Lilith"].lon < 360.0
