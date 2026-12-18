# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Subject: one set of inputs + conventions on the clean-room ``horoskopos_core`` engine.

All positions, houses, and angles are computed directly on the
``horoskopos_core`` DE441/HEPH2 + ERFA astronomy engine with every convention
explicit in ``Settings``.
"""

from __future__ import annotations

import datetime as _dt
import math
from dataclasses import dataclass, field, replace
from functools import cached_property
from zoneinfo import ZoneInfo

import horoskopos_core
from horoskopos_core import apparent, lunar
from horoskopos_core.houses import (
    HOUSE_SYSTEMS,
    PolarHousesError,
    angles as _core_angles,
    house_index,
    houses as _core_houses,
    houses_reversed,
)

from horoskopos._core import ephemeris as _ephemeris

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")

PLANET_ON_FIRST = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
                   "Uranus", "Neptune", "Pluto")  # equal houses starting from a planet's longitude

_BODY = {
    "Sun": "sun", "Moon": "moon", "Mercury": "mercury", "Venus": "venus",
    "Mars": "mars", "Jupiter": "jupiter", "Saturn": "saturn", "Uranus": "uranus",
    "Neptune": "neptune", "Pluto": "pluto", "Chiron": "chiron", "Pholus": "pholus",
    "Ceres": "ceres", "Pallas": "pallas", "Juno": "juno", "Vesta": "vesta",
    "Earth": "earth",
}
DEFAULT_OBJECTS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus",
                   "Neptune", "Pluto", "North Node", "South Node", "Lilith", "Chiron")


@dataclass(frozen=True)
class Settings:
    """Every convention that changes a chart's numbers. Defaults = the common Western standard."""

    house_system: str = "P"            # house letter (see HOUSE_SYSTEMS) or "<Planet> on first"
    zodiac: str = "tropical"           # "tropical" | "sidereal"
    ayanamsa: str = "LAHIRI"           # ayanamsa name, used when zodiac == "sidereal"
    perspective: str = "geocentric"    # "geocentric" | "topocentric" | "heliocentric" | "barycentric"
    position: str = "apparent"         # "apparent" (light-time+aberration+nutation) | "true" | "astrometric"
    node: str = "true"                 # "true" (osculating) | "mean"
    lilith: str = "mean"               # "mean" | "true" (osculating apogee) | "interpolated"
    altitude_m: float = 0.0            # observer height, topocentric only
    polar_fallback: str | None = None  # None = raise inside the polar circle; or a letter, e.g. "O" (Porphyry)
    precession: str = "vondrak"        # "vondrak" | "swiss" | "iau2006"

    def __post_init__(self):
        if self.zodiac not in ("tropical", "sidereal"):
            raise ValueError(f"unknown zodiac {self.zodiac!r}; expected 'tropical' or 'sidereal'")
        if self.node not in ("true", "mean"):
            raise ValueError(f"unknown node mode {self.node!r}; expected 'true' or 'mean'")
        if self.lilith not in ("mean", "true", "interpolated"):
            raise ValueError(f"unknown lilith mode {self.lilith!r}; expected 'mean', 'true', or 'interpolated'")
        if self.perspective not in apparent.PERSPECTIVES:
            raise ValueError(f"unknown perspective {self.perspective!r}; expected one of {apparent.PERSPECTIVES}")
        if self.position not in apparent.POSITION_MODES:
            raise ValueError(f"unknown position mode {self.position!r}; expected one of {apparent.POSITION_MODES}")
        if self.precession not in apparent.PRECESSION_MODELS:
            raise ValueError(f"unknown precession model {self.precession!r}; expected one of {apparent.PRECESSION_MODELS}")
        try:
            alt_ok = math.isfinite(float(self.altitude_m))
        except (TypeError, ValueError):
            alt_ok = False
        if not alt_ok:
            raise ValueError(f"altitude_m must be finite, got {self.altitude_m!r}")
        if not (
            isinstance(self.house_system, str)
            and (
                self.house_system in HOUSE_SYSTEMS
                or (self.house_system.endswith(" on first") and self.house_system.removesuffix(" on first") in PLANET_ON_FIRST)
            )
        ):
            raise ValueError(f"unknown house system {self.house_system!r}")
        if self.polar_fallback is not None and self.polar_fallback not in HOUSE_SYSTEMS:
            raise ValueError(f"unknown polar_fallback {self.polar_fallback!r}")


@dataclass(frozen=True)
class Position:
    name: str
    lon: float
    lat: float
    distance: float
    speed: float
    ra: float
    dec: float
    sign: str = field(init=False)
    degree: float = field(init=False)
    retrograde: bool = field(init=False)

    def __post_init__(self):
        object.__setattr__(self, "sign", SIGNS[int(self.lon // 30) % 12])
        object.__setattr__(self, "degree", self.lon % 30)
        object.__setattr__(self, "retrograde", self.speed < 0)


class Subject:
    def __init__(self, year, month, day, hour=12, minute=0, second=0.0, *, lat, lon,
                 tz="UTC", name="Subject", fold: int = 0, settings: Settings | None = None, **overrides):
        if fold not in (0, 1):
            raise ValueError(f"fold must be 0 or 1, got {fold!r}")
        sec_f = float(second)
        if not (math.isfinite(sec_f) and 0.0 <= sec_f < 60.0):
            raise ValueError(f"second must be finite and in [0, 60), got {second!r}")
        self.name = name
        self.lat, self.lon = float(lat), float(lon)
        self.tz = tz
        local_naive = _dt.datetime(year, month, day, hour, minute) + _dt.timedelta(
            microseconds=round(sec_f * 1_000_000)
        )
        self.local = local_naive.replace(tzinfo=ZoneInfo(tz), fold=fold)
        self.utc = self.local.astimezone(_dt.timezone.utc)
        self.settings = replace(settings or Settings(), **overrides)
        u = self.utc
        self.jd_ut = horoskopos_core.time.julday(
            u.year, u.month, u.day,
            u.hour + u.minute / 60 + (u.second + u.microsecond / 1e6) / 3600,
        )
        self.jd_tt = float(horoskopos_core.time.ut_to_tt(self.jd_ut))

    # ------------------------------------------------------------------ core
    def _ayanamsa(self) -> str | None:
        return self.settings.ayanamsa if self.settings.zodiac == "sidereal" else None

    @cached_property
    def _positions(self) -> dict[str, Position]:
        s = self.settings
        eph = _ephemeris()
        ayan = self._ayanamsa()
        obs = (self.lat, self.lon, s.altitude_m) if s.perspective == "topocentric" else None
        out: dict[str, Position] = {}
        node_pt = None

        body_names = (
            DEFAULT_OBJECTS
            + ("Ceres", "Pallas", "Juno", "Vesta", "Pholus")
            + (("Earth",) if s.perspective in ("heliocentric", "barycentric") else ())
        )
        for name in body_names:
            if s.perspective == "heliocentric" and name in ("Sun", "North Node", "South Node", "Lilith"):
                continue
            if name in ("North Node", "South Node"):
                if node_pt is None:
                    node_pt = (
                        lunar.true_node(eph, self.jd_tt, precession=s.precession, ayanamsa=ayan)
                        if s.node == "true"
                        else lunar.mean_node(self.jd_tt, precession=s.precession, ayanamsa=ayan, eph=eph)
                    )
                if name == "North Node":
                    out[name] = Position(
                        name,
                        float(node_pt.lon),
                        float(node_pt.lat),
                        float(node_pt.dist),
                        float(node_pt.speed),
                        float(node_pt.ra),
                        float(node_pt.dec),
                    )
                else:
                    out[name] = Position(
                        name,
                        (float(node_pt.lon) + 180.0) % 360.0,
                        -float(node_pt.lat),
                        float(node_pt.dist),
                        float(node_pt.speed),
                        (float(node_pt.ra) + 180.0) % 360.0,
                        -float(node_pt.dec),
                    )
            elif name == "Lilith":
                if s.lilith == "mean":
                    pt = lunar.mean_apogee(self.jd_tt, precession=s.precession, ayanamsa=ayan, eph=eph)
                elif s.lilith == "true":
                    pt = lunar.true_apogee(eph, self.jd_tt, precession=s.precession, ayanamsa=ayan)
                elif s.lilith == "interpolated":
                    pt = lunar.interpolated_apogee(eph, self.jd_tt, precession=s.precession, ayanamsa=ayan)
                else:
                    raise ValueError(f"unknown lilith mode {s.lilith!r}")
                out[name] = Position(
                    name,
                    float(pt.lon),
                    float(pt.lat),
                    float(pt.dist),
                    float(pt.speed),
                    float(pt.ra),
                    float(pt.dec),
                )
            else:
                body_key = _BODY[name]
                app = apparent.apparent(
                    eph,
                    body_key,
                    self.jd_tt,
                    precession=s.precession,
                    perspective=s.perspective,
                    observer=obs,
                    ut1=self.jd_ut,
                    mode=s.position,
                    ayanamsa=ayan,
                )
                spd = apparent.longitude_speed(
                    eph,
                    body_key,
                    self.jd_tt,
                    precession=s.precession,
                    perspective=s.perspective,
                    observer=obs,
                    ut1=self.jd_ut,
                    mode=s.position,
                    ayanamsa=ayan,
                )
                out[name] = Position(
                    name,
                    float(app.lon),
                    float(app.lat),
                    float(app.dist),
                    float(spd),
                    float(app.ra),
                    float(app.dec),
                )
        return out

    def positions(self) -> dict[str, Position]:
        return dict(self._positions)

    @cached_property
    def _houses(self):
        s = self.settings
        eph = _ephemeris()
        ayan = self._ayanamsa()
        if s.house_system.endswith(" on first"):
            planet = s.house_system.removesuffix(" on first")
            if planet not in PLANET_ON_FIRST:
                raise ValueError(f"unknown planet-on-first system {s.house_system!r}")
            ang = _core_angles(
                self.jd_tt,
                self.jd_ut,
                self.lat,
                self.lon,
                precession=s.precession,
                ayanamsa=ayan,
                eph=eph,
            )
            if planet not in self._positions:
                raise ValueError(
                    f"house_system {s.house_system!r} is unavailable for perspective={s.perspective!r}"
                )
            start = self._positions[planet].lon
            cusps = tuple((start + 30.0 * i) % 360.0 for i in range(12))
            ascmc = (ang["ASC"], ang["MC"], ang["ARMC"], ang["Vertex"], ang["East Point"])
            self.house_system_used = s.house_system
        else:
            if s.house_system not in HOUSE_SYSTEMS:
                raise ValueError(f"unknown house system {s.house_system!r}")
            res = _core_houses(
                self.jd_tt,
                self.jd_ut,
                self.lat,
                self.lon,
                s.house_system,
                precession=s.precession,
                ayanamsa=ayan,
                eph=eph,
                polar_fallback=s.polar_fallback,
            )
            self.house_system_used = res.system
            cusps = res.cusps
            ascmc = (res.asc, res.mc, res.armc, res.vertex, res.east_point)
        return cusps, ascmc

    @property
    def effective_house_system(self) -> str:
        """The house system actually used (differs from Settings only after an explicit polar_fallback)."""
        self._houses
        return getattr(self, "house_system_used", self.settings.house_system)

    def houses(self) -> tuple[float, ...]:
        """House cusps (12, or 36 Gauquelin sectors for 'G'), 1-indexed order."""
        return self._houses[0]

    def angles(self) -> dict[str, float]:
        a = self._houses[1]
        return {"ASC": a[0], "MC": a[1], "ARMC": a[2], "Vertex": a[3], "East Point": a[4],
                "DSC": (a[0] + 180) % 360, "IC": (a[1] + 180) % 360}

    def houses_reversed(self) -> bool:
        """True when cusps run backwards along the ecliptic (happens inside the polar circles)."""
        return houses_reversed(self.houses())

    def house_of(self, lon: float) -> int:
        """House number containing ecliptic longitude ``lon`` (cusp belongs to its own house).

        Works for reversed cusp order too: then house n runs from cusp n *backwards* to cusp n+1.
        """
        return house_index(lon, self.houses())

    def house_placements(self) -> dict[str, int]:
        return {name: self.house_of(p.lon) for name, p in self._positions.items()}

    def relocated(self, lat: float, lon: float, name: str | None = None) -> "Subject":
        """The same birth moment (same UTC instant) seen from another place: planets
        unchanged, angles and houses recomputed. Used for relocation / 'places' work."""
        u = self.utc
        return Subject(u.year, u.month, u.day, u.hour, u.minute, u.second + u.microsecond / 1e6,
                       lat=lat, lon=lon, tz="UTC", name=name or f"{self.name} (relocated)",
                       settings=self.settings)

    def __repr__(self):
        return f"Subject({self.name!r}, {self.local.isoformat()}, {self.lat}, {self.lon}, {self.settings})"
