# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Feature registry: every native MIT capability across ``horoskopos`` and ``horoskopos_core``.

Entry points are ``"module:attribute"`` (either relative to ``horoskopos`` or a
``horoskopos_core...`` module path). ``tests/test_horoskopos.py`` resolves every
entry point via ``cap.resolve()``, so this registry cannot drift from the code.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass

HOROSKOPOS = "horoskopos"
CORE = "horoskopos_core"


@dataclass(frozen=True)
class Capability:
    name: str
    category: str
    impls: dict[str, str]
    canonical: str
    why: str = ""

    def resolve(self, engine: str | None = None):
        engine = engine or self.canonical
        mod, _, attr = self.impls[engine].partition(":")
        mod_name = mod if (mod == "horoskopos_core" or mod.startswith("horoskopos_core.") or mod == "horoskopos" or mod.startswith("horoskopos.")) else f"horoskopos.{mod}"
        obj = importlib.import_module(mod_name)
        for part in filter(None, attr.split(".")):
            obj = getattr(obj, part)
        return obj


def _c(name: str, cat: str, canonical: str, why: str = "", **impls: str) -> Capability:
    return Capability(name, cat, impls, canonical, why)


CAPABILITIES: list[Capability] = [
    # ---------------------------------------------------------------- core astronomy & chart geometry
    _c(
        "Planet / point positions (DE441 HEPH2 + ERFA)",
        "core",
        HOROSKOPOS,
        "10 planets, lunar nodes (true/mean), Lilith (mean/true/interpolated), apparent/true/astrometric modes",
        horoskopos="subject:Subject.positions",
        horoskopos_core="horoskopos_core.apparent:apparent",
    ),
    _c(
        "House systems (all 26 systems + planet-on-first, polar handling)",
        "core",
        HOROSKOPOS,
        "All 26 quadrant/equal/whole-sign/Gauquelin systems, direction-aware winding, explicit PolarHousesError",
        horoskopos="subject:Subject.houses",
        horoskopos_core="horoskopos_core.houses:HOUSE_SYSTEMS",
    ),
    _c(
        "Angles: ASC, MC, DSC, IC, Vertex, East Point, ARMC",
        "core",
        HOROSKOPOS,
        "Exact ecliptic/horizon/meridian geometry on ERFA obliquity & GAST",
        horoskopos="subject:Subject.angles",
        horoskopos_core="horoskopos_core.houses:angles",
    ),
    _c(
        "Sidereal zodiac / 23 ayanamsas",
        "core",
        CORE,
        "Lahiri, True Citra (Spica), Fagan-Bradley, Raman, Krishnamurti, Yukteshwar, Babylonian & Hipparchos systems",
        horoskopos_core="horoskopos_core.ayanamsa:AYANAMSA_NAMES",
        horoskopos="subject:Settings",
    ),
    _c(
        "Perspectives: geocentric, topocentric, heliocentric, barycentric",
        "core",
        HOROSKOPOS,
        "Full observer-parallax topocentric and solar-system frame transforms",
        horoskopos="subject:Settings",
        horoskopos_core="horoskopos_core.apparent:apparent",
    ),
    _c(
        "Asteroids & centaurs (Ceres, Pallas, Juno, Vesta, Chiron, Pholus)",
        "core",
        HOROSKOPOS,
        "Integrated DE441/small-body HEPH2 tiles (no osculating-element fallback)",
        horoskopos="subject:Subject.positions",
        horoskopos_core="horoskopos_core.ephem:Ephemeris",
    ),
    _c(
        "Fixed stars (43 Hipparcos/SIMBAD stars & ayanamsa anchors)",
        "core",
        CORE,
        "40 traditional magnitude-1/2 stars + 3 ayanamsa anchors with proper motion & parallax",
        horoskopos_core="horoskopos_core.stars:STAR_CATALOG",
        horoskopos="facts:star_contacts",
    ),
    _c(
        "Solar & lunar eclipses (Besselian fundamental-plane classification)",
        "events",
        CORE,
        "Total, annular, hybrid, partial solar and total, partial, penumbral lunar eclipses",
        horoskopos_core="horoskopos_core.eclipses:find_eclipses",
    ),
    _c(
        "Time scales & Delta-T (UT/TT/TDB, IERS/USNO + Espenak-Meeus)",
        "core",
        CORE,
        "Julian day conversion, historical/future Delta-T, Vondrak/IAU2006/Swiss precession & GAST",
        horoskopos_core="horoskopos_core.time:ut_to_tt",
    ),
    _c(
        "Lunar nodes & Lilith apogees (true/mean node; mean/true/interpolated apogee)",
        "core",
        CORE,
        "Osculating and Simon/Chapront mean theories",
        horoskopos_core="horoskopos_core.lunar:true_node",
    ),

    # ---------------------------------------------------------------- traditional doctrine & time lords
    _c(
        "Traditional doctrine: sign/degree aspects, aversions, overcoming, sect, halb/hayz",
        "traditional",
        HOROSKOPOS,
        "Whole-sign (Hellenistic) and moiety/modern degree orbs with out-of-sign flags",
        horoskopos="traditional:Traditional.aspects",
    ),
    _c(
        "Essential dignities, receptions, house rulers, dispositors & solar phase",
        "traditional",
        HOROSKOPOS,
        "Egyptian bounds, Chaldean faces, Dorothean triplicity, cazimi/combust/under beams, bonification/enclosure",
        horoskopos="traditional:Traditional.testimonies",
    ),
    _c(
        "Hermetic lots (Fortune, Spirit, Eros, Necessity, Courage, Victory, Nemesis)",
        "traditional",
        HOROSKOPOS,
        "Sect-aware traditional lot formulas",
        horoskopos="traditional:Traditional.lots",
    ),
    _c(
        "Synastry, composite & Davison relationship charts",
        "traditional",
        HOROSKOPOS,
        "Cross-chart aspects, directional house overlays, receptions, composite midpoints & Davison charts",
        horoskopos="relationships:synastry",
    ),
    _c(
        "Profections, Firdaria (Abu Ma'shar) & Zodiacal Releasing (Valens L1-L4)",
        "predictive",
        HOROSKOPOS,
        "Clean-room traditional time-lord engines with peaks & loosing of the bond",
        horoskopos="timelords:zodiacal_releasing",
    ),
    _c(
        "Firdaria planetary periods (diurnal/nocturnal major & sub-lords)",
        "predictive",
        HOROSKOPOS,
        "75-year Persian-Arabic time-lord sequence",
        horoskopos="timelords:firdaria",
    ),

    # ---------------------------------------------------------------- modern, predictive & lunations
    _c(
        "Uranian / cosmobiology midpoints",
        "aspects",
        HOROSKOPOS,
        "Direct & 45-degree dial midpoint hits across natal points and angles",
        horoskopos="facts:midpoint_hits",
    ),
    _c(
        "LLM fact sheet (Markdown/JSON) with birth-time sensitivity & fixed stars",
        "output",
        HOROSKOPOS,
        "Structured chart context for LLM interpreters",
        horoskopos="facts:build_facts",
    ),
    _c(
        "Unified forecast timeline with convergence windows",
        "predictive",
        HOROSKOPOS,
        "Profections, firdaria, releasing, transits, stations, ingresses, eclipses, returns, progressions, solar arc, lunations",
        horoskopos="forecast:forecast",
    ),
    _c(
        "Lunations vs natal chart, phase returns & progressed lunation cycle",
        "events",
        HOROSKOPOS,
        "New/full moons, house axes, eclipse flags, lunation charts, time-lord links",
        horoskopos="lunations:lunations",
    ),
    _c(
        "Relocated chart (same UTC instant, new coordinates)",
        "predictive",
        HOROSKOPOS,
        "Recomputes angles and house cusps while keeping planetary longitudes invariant",
        horoskopos="subject:Subject.relocated",
    ),

    # ---------------------------------------------------------------- Vedic (Jyotisha)
    _c(
        "Vedic birth chart, D1-D60 divisional charts, panchanga, shadbala, ashtakavarga & Vimshottari dashas",
        "vedic",
        CORE,
        "Built-in MIT Jyotisha engine over horoskopos_core DE441/ERFA",
        horoskopos_core="horoskopos_core.vedic:calculate_birth_chart",
    ),
    _c(
        "Vedic divisional charts (D1-D60)",
        "vedic",
        CORE,
        "Parashari varga computations",
        horoskopos_core="horoskopos_core.vedic.divisional:compute_divisional_chart",
    ),
    _c(
        "Vedic panchanga (tithi, nakshatra, yoga, karana, vara)",
        "vedic",
        CORE,
        "Lunar day, nakshatra pada, yoga, karana and weekday calculations",
        horoskopos_core="horoskopos_core.vedic.panchanga:create_panchanga",
    ),
    _c(
        "Vedic Shadbala planetary strength engine",
        "vedic",
        CORE,
        "Six-fold planetary strength (Sthana, Dig, Kaala, Chesta, Naisargika, Drik)",
        horoskopos_core="horoskopos_core.vedic.strengths:compute_shadbala",
    ),
    _c(
        "Vedic Ashtakavarga bindu tables",
        "vedic",
        CORE,
        "Bhinnashtakavarga and Sarvashtakavarga transit strength",
        horoskopos_core="horoskopos_core.vedic.ashtakavarga:calculate_ashtakavarga_for_chart",
    ),
    _c(
        "Vedic Vimshottari dasha timeline",
        "vedic",
        CORE,
        "120-year Mahadasha/Antardasha/Pratyantardasha sequence from Moon nakshatra",
        horoskopos_core="horoskopos_core.vedic.vimshottari:calculate_vimshottari_dashas",
    ),
]


def capabilities(category: str | None = None, engine: str | None = None) -> list[Capability]:
    return [
        c
        for c in CAPABILITIES
        if (category is None or c.category == category) and (engine is None or engine in c.impls)
    ]
