# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Apparent geocentric positions (what astrology uses), built on ERFA (BSD).

Pipeline for a body at Terrestrial Time `tt` (Julian date):
  1. TT -> TDB (ERFA dtdb, geocentre)
  2. light-time: body at t - tau, Earth at t, iterated
  3. gravitational light deflection by the Sun (ERFA ld) - not for the Sun itself
  4. annual aberration (ERFA ab, relativistic) from Earth's barycentric velocity
  5. frame bias + precession + nutation to the true equator/equinox of date
  6. rotation by the true obliquity -> ecliptic longitude/latitude of date
  7. optional sidereal shift (`ayanamsa=`): numeric degrees or "spica" / "true_chitra"

Precession / obliquity models (`precession=`):
  "vondrak"  (default) Vondrak et al. 2011 long-term precession with the mean
             obliquity of the *same* model (angle between its equator and
             ecliptic poles). Self-consistent over +-200,000 years, so it is
             the right choice for every tile (DE441 spans -13200..17191).
  "swiss"    Vondrak precession with the IAU 2006 polynomial obliquity. This is
             what Swiss Ephemeris output matches (to ~0.005" in longitude over
             1200-4800). Outside about 0..5000 the polynomial obliquity drifts
             away from the true one (by ~1 deg near the DE441 limits): use only
             for Swiss-compatibility in historical/near-future dates.
  "iau2006"  IAU 2006 precession and obliquity: best near J2000, degrades over
             millennia.
Nutation: IAU 2000A ("2000a", default) or 2000B ("2000b"). Both series carry
small time-dependent terms fitted to modern data; over +-15,000 years they
are extrapolations (a few arcseconds), far below anything astrological.
"""
from __future__ import annotations

from dataclasses import dataclass

import erfa
import numpy as np

DJM0 = 2400000.5
PRECESSION_MODELS = ("vondrak", "swiss", "iau2006")
AYANAMSA_MODELS = ("spica", "true_chitra")
PERSPECTIVES = ("geocentric", "topocentric", "heliocentric", "barycentric")
POSITION_MODES = ("apparent", "astrometric", "true")
OMEGA_EARTH_RAD_S = 7.292115146706979e-5
OMEGA_EARTH_RAD_DAY = OMEGA_EARTH_RAD_S * 86400.0

# SIMBAD / Hipparcos (van Leeuwen 2007) ICRS J2000.0 astrometry for Spica (Alpha Virginis, HIP 65474).
# Used by True Chitra Paksha ayanamsa (Spica anchored at 180 deg sidereal).
SPICA_HIP65474 = {
    "ra_deg": 201.2982473616,
    "dec_deg": -11.1613194851,
    "pm_ra_mas_yr": -42.350,      # mu_alpha * cos(delta)
    "pm_dec_mas_yr": -30.670,
    "parallax_mas": 13.0600,
    "epoch_jd": 2451545.0,       # J2000.0
}
_MAS_TO_RAD = np.pi / (180.0 * 3600.0 * 1000.0)


@dataclass
class Apparent:
    lon: np.ndarray       # degrees, ecliptic of date (true equinox, or sidereal if ayanamsa set)
    lat: np.ndarray       # degrees
    dist: np.ndarray      # AU (light-time corrected geometric distance; inf for fixed stars)
    ra: np.ndarray        # degrees, true equator of date
    dec: np.ndarray       # degrees


def _unit(v):
    return v / np.linalg.norm(v, axis=0)


def tt_to_tdb(tt):
    tt = np.atleast_1d(np.asarray(tt, float))
    return tt + erfa.dtdb(DJM0, tt - DJM0, 0.0, 0.0, 0.0, 0.0) / 86400.0


def vondrak_obliquity(tt):
    """Mean obliquity of date (rad) from the Vondrak 2011 long-term model:
    the angle between its mean equator pole and ecliptic pole."""
    epj = erfa.epj(DJM0, np.atleast_1d(np.asarray(tt, float)) - DJM0)
    pe, pc = erfa.ltpequ(epj), erfa.ltpecl(epj)
    return np.arctan2(np.linalg.norm(np.cross(pe, pc), axis=-1), np.einsum("ni,ni->n", pe, pc))


def mean_npb_matrix(tt, precession="vondrak"):
    """GCRS -> mean equator & equinox of date, plus mean obliquity (rad).
    Returns (R [N,3,3], epsa [N])."""
    tt = np.atleast_1d(np.asarray(tt, float))
    d1, d2 = DJM0, tt - DJM0
    if precession == "iau2006":
        gamb, phib, psib, epsa = erfa.pfw06(d1, d2)
        R = erfa.fw2m(gamb, phib, psib, epsa)
    elif precession in ("vondrak", "swiss"):
        R = erfa.ltpb(erfa.epj(d1, d2))           # GCRS -> mean equator/equinox of date (with bias)
        epsa = vondrak_obliquity(tt) if precession == "vondrak" else erfa.obl06(d1, d2)
    else:
        raise ValueError(f"precession must be one of {PRECESSION_MODELS}, not {precession!r}")
    return R, epsa


def npb_matrix(tt, precession="vondrak", nutation="2000a"):
    """GCRS -> true equator & equinox of date, plus true obliquity (rad).
    Returns (R [N,3,3], eps [N])."""
    tt = np.atleast_1d(np.asarray(tt, float))
    d1, d2 = DJM0, tt - DJM0
    if nutation == "2000a":
        dpsi, deps = erfa.nut06a(d1, d2)
    elif nutation == "2000b":
        dpsi, deps = erfa.nut00b(d1, d2)
    else:
        raise ValueError(f"nutation must be '2000a' or '2000b', not {nutation!r}")
    if precession == "iau2006":
        gamb, phib, psib, epsa = erfa.pfw06(d1, d2)
        R = erfa.fw2m(gamb, phib, psib + dpsi, epsa + deps)
    elif precession in ("vondrak", "swiss"):
        P, epsa = mean_npb_matrix(tt, precession)
        R = erfa.numat(epsa, dpsi, deps) @ P
    else:
        raise ValueError(f"precession must be one of {PRECESSION_MODELS}, not {precession!r}")
    return R, epsa + deps


def apparent_star(
    eph,
    ra_deg,
    dec_deg,
    tt,
    *,
    pm_ra_mas_yr=0.0,
    pm_dec_mas_yr=0.0,
    parallax_mas=0.0,
    epoch_jd=2451545.0,
    precession="vondrak",
    nutation="2000a",
    deflection=True,
    aberration=True,
    _anchors=None,
):
    """Apparent geocentric position of a catalog star at TT Julian date(s).

    Applies linear space motion (proper motion in mas/yr where `pm_ra_mas_yr`
    includes cos(dec)), annual parallax, solar gravitational light deflection,
    relativistic annual aberration, and the exact same NPB/obliquity transform
    as `apparent()`.
    """
    scalar = np.ndim(tt) == 0
    tt = np.atleast_1d(np.asarray(tt, float))
    if tt.ndim != 1:
        raise ValueError("tt must be a scalar or 1D array")
    tdb = tt_to_tdb(tt)
    c = eph.clight * 86400.0
    au = eph.au
    obs_anchor = None if _anchors is None else np.broadcast_to(_anchors[0], tdb.shape)

    E, Ev = eph.state("earth", tdb, anchor=obs_anchor)
    S = eph.position("sun", tdb, anchor=tdb if obs_anchor is None else obs_anchor)

    ra0 = np.radians(ra_deg)
    dec0 = np.radians(dec_deg)
    ca, sa = np.cos(ra0), np.sin(ra0)
    cd, sd = np.cos(dec0), np.sin(dec0)
    p0 = np.array([cd * ca, cd * sa, sd], dtype=float)[:, None]
    e_ra = np.array([-sa, ca, 0.0], dtype=float)[:, None]
    e_dec = np.array([-sd * ca, -sd * sa, cd], dtype=float)[:, None]

    dt_yr = (tdb - epoch_jd) / 365.25
    pm_vec = (pm_ra_mas_yr * _MAS_TO_RAD) * e_ra + (pm_dec_mas_yr * _MAS_TO_RAD) * e_dec
    plx_rad = parallax_mas * _MAS_TO_RAD
    p = p0 + pm_vec * dt_yr[None, :] - plx_rad * (E / au)
    u = _unit(p)

    if deflection:
        e = E - S
        em = np.linalg.norm(e, axis=0) / au
        u = erfa.ld(1.0, u.T, u.T, (e / (em * au)).T, em, 1e-6 / np.maximum(em * em, 1.0)).T
    if aberration:
        v = Ev / c
        s = np.linalg.norm(E - S, axis=0) / au
        bm1 = np.sqrt(1.0 - (v * v).sum(0))
        u = erfa.ab(u.T, v.T, s, bm1).T

    R, eps = npb_matrix(tt, precession, nutation)
    w = np.einsum("nij,jn->in", R, u)
    ra = np.degrees(np.arctan2(w[1], w[0])) % 360.0
    dec = np.degrees(np.arcsin(np.clip(w[2], -1.0, 1.0)))
    ce, se = np.cos(eps), np.sin(eps)
    x, y, z = w[0], ce * w[1] + se * w[2], -se * w[1] + ce * w[2]
    lon = np.degrees(np.arctan2(y, x)) % 360.0
    lat = np.degrees(np.arcsin(np.clip(z, -1.0, 1.0)))
    dist = np.full_like(lon, np.inf)
    if scalar:
        return Apparent(*(a[0] for a in (lon, lat, dist, ra, dec)))
    return Apparent(lon, lat, dist, ra, dec)


def spica_ayanamsa(
    eph,
    tt,
    precession="vondrak",
    nutation="2000a",
    deflection=True,
    aberration=True,
    _anchors=None,
):
    """True Chitra Paksha ayanamsa (degrees): anchors apparent Spica (HIP 65474)
    at 180 deg in the true ecliptic/equinox of date."""
    from . import ayanamsa as _ayanamsa

    return _ayanamsa.ayanamsa_deg(
        "TRUE_CITRA",
        tt,
        eph=eph,
        precession=precession,
        nutation=nutation,
        deflection=deflection,
        aberration=aberration,
        _anchors=_anchors,
    )


def _resolve_ayanamsa(eph, ayanamsa, tt, precession, nutation, deflection, aberration, _anchors):
    if ayanamsa is None:
        return None
    if isinstance(ayanamsa, str):
        from .ayanamsa import ayanamsa_deg
        return np.atleast_1d(
            np.asarray(
                ayanamsa_deg(
                    ayanamsa,
                    tt,
                    eph=eph,
                    precession=precession,
                    nutation=nutation,
                    deflection=deflection,
                    aberration=aberration,
                    _anchors=_anchors,
                ),
                dtype=float,
            )
        )
    deg = np.broadcast_to(np.asarray(ayanamsa, dtype=float), tt.shape)
    if not np.isfinite(deg).all():
        raise ValueError("ayanamsa must be finite")
    return deg


def _validate_observer(observer):
    if observer is None:
        raise ValueError("observer=(lat_deg, lon_deg, alt_m) is required for perspective='topocentric'")
    try:
        items = tuple(observer)
    except TypeError:
        raise ValueError("observer must be a 3-tuple (lat_deg, lon_deg, alt_m)") from None
    if len(items) != 3:
        raise ValueError("observer must be a 3-tuple (lat_deg, lon_deg, alt_m)")
    lat_deg, lon_deg, alt_m = (float(items[0]), float(items[1]), float(items[2]))
    if not (np.isfinite(lat_deg) and np.isfinite(lon_deg) and np.isfinite(alt_m)):
        raise ValueError("observer coordinates must be finite")
    if not (-90.0 <= lat_deg <= 90.0):
        raise ValueError("observer latitude must be in [-90, 90] degrees")
    return lat_deg, lon_deg, alt_m


def _topocentric_gcrs_offset(
    tt,
    observer,
    ut1,
    R_npb,
    precession="vondrak",
    nutation="2000a",
):
    """Compute topocentric observer GCRS offset (r_obs [3,N] km, v_obs [3,N] km/day)."""
    lat_deg, lon_deg, alt_m = _validate_observer(observer)
    r_itrs = erfa.gd2gc(1, np.radians(lon_deg), np.radians(lat_deg), alt_m) / 1000.0
    from . import time as _time
    if ut1 is None:
        ut1_arr = np.atleast_1d(np.asarray(_time.tt_to_ut(tt), float))
    else:
        ut1_arr = np.broadcast_to(np.atleast_1d(np.asarray(ut1, float)), tt.shape)
        if not np.isfinite(ut1_arr).all():
            raise ValueError("ut1 must be finite")
    gast = np.broadcast_to(
        np.atleast_1d(
            np.asarray(_time.gast_rad(tt, ut1_arr, precession=precession, nutation=nutation), float)
        ),
        tt.shape,
    )
    cg, sg = np.cos(gast), np.sin(gast)
    rx, ry, rz = r_itrs
    x_true = cg * rx - sg * ry
    y_true = sg * rx + cg * ry
    z_true = np.broadcast_to(rz, tt.shape)
    r_true = np.vstack((x_true, y_true, z_true))
    v_true = np.vstack((
        -OMEGA_EARTH_RAD_DAY * y_true,
        OMEGA_EARTH_RAD_DAY * x_true,
        np.zeros_like(x_true),
    ))
    r_obs = np.einsum("nji,jn->in", R_npb, r_true)
    v_obs = np.einsum("nji,jn->in", R_npb, v_true)
    return r_obs, v_obs


def _light_time(eph, body, tdb, E, iterations=4):
    """tau (days) such that |P(tdb - tau) - E(tdb)| = c tau."""
    c = eph.clight * 86400.0
    P = eph.position(body, tdb)
    tau = np.linalg.norm(P - E, axis=0) / c
    for _ in range(iterations - 1):
        P = eph.position(body, tdb - tau)
        tau = np.linalg.norm(P - E, axis=0) / c
    return tau


def apparent(
    eph,
    body,
    tt,
    precession="vondrak",
    nutation="2000a",
    deflection=True,
    aberration=True,
    light_time=True,
    ayanamsa=None,
    _anchors=None,
    perspective="geocentric",
    observer=None,
    ut1=None,
    mode="apparent",
):
    """Apparent position of `body` at TT Julian date(s).

    `perspective`: "geocentric" (default), "topocentric" (requires `observer=(lat_deg, lon_deg, alt_m)`),
    "heliocentric", or "barycentric".
    `mode`: "apparent" (default), "astrometric" (`light_time=True, deflection=False, aberration=False`),
    or "true" (`light_time=False, deflection=False, aberration=False`).
    `ayanamsa`: None (tropical, default), a float/array offset in degrees, or any published
    ayanamsa name (e.g. "LAHIRI", "TRUE_CITRA", "spica", "true_chitra", "FAGAN_BRADLEY").
    `_anchors` (internal, used by longitude_speed): a pair (tdb0, tau0) of
    reference times; observer-side quantities are then evaluated with the
    slices covering tdb0 and the body with those covering tdb0 - tau0."""
    if perspective not in PERSPECTIVES:
        raise ValueError(f"perspective must be one of {PERSPECTIVES}, not {perspective!r}")
    if mode not in POSITION_MODES:
        raise ValueError(f"mode must be one of {POSITION_MODES}, not {mode!r}")
    if mode == "astrometric":
        light_time, deflection, aberration = True, False, False
    elif mode == "true":
        light_time, deflection, aberration = False, False, False
    if perspective in ("geocentric", "topocentric") and body == "earth":
        raise ValueError(f"{perspective} position of the Earth is undefined")
    if perspective == "heliocentric" and body == "sun":
        raise ValueError("heliocentric position of the Sun is undefined")
    scalar = np.ndim(tt) == 0
    tt = np.atleast_1d(np.asarray(tt, float))
    if tt.ndim != 1:
        raise ValueError("tt must be a scalar or 1D array")
    R, eps = npb_matrix(tt, precession, nutation)
    tdb = tt_to_tdb(tt)
    c = eph.clight * 86400.0                     # km/day
    au = eph.au
    if _anchors is None:
        obs_anchor, body_anchor = None, None
    else:
        obs_anchor = np.broadcast_to(_anchors[0], tdb.shape)
        body_anchor = np.broadcast_to(_anchors[0] - _anchors[1], tdb.shape)

    def pos(b, t, anchor):
        return eph.position(b, t, anchor=t if anchor is None else anchor)

    if perspective in ("geocentric", "topocentric"):
        E, Ev = eph.state("earth", tdb, anchor=obs_anchor)
        S = pos("sun", tdb, obs_anchor)
        if perspective == "topocentric":
            r_obs, v_obs = _topocentric_gcrs_offset(
                tt, observer, ut1, R, precession=precession, nutation=nutation
            )
            E = E + r_obs
            Ev = Ev + v_obs
    elif perspective == "heliocentric":
        E, Ev = eph.state("sun", tdb, anchor=obs_anchor)
        deflection = False
        aberration = False
    else:  # barycentric
        E = np.zeros((3, tdb.size), dtype=float)
        Ev = np.zeros((3, tdb.size), dtype=float)
        deflection = False
        aberration = False

    if light_time:
        tau = (np.broadcast_to(_anchors[1], tdb.shape).copy()
               if _anchors is not None else np.zeros_like(tdb))
        for _ in range(4):
            P = pos(body, tdb - tau, body_anchor)
            tau = np.linalg.norm(P - E, axis=0) / c
    else:
        tau = np.zeros_like(tdb)
        P = pos(body, tdb, body_anchor)
    p = P - E
    dist = np.linalg.norm(p, axis=0)
    u = p / dist
    if deflection and body != "sun":
        Sd = pos("sun", tdb - tau, body_anchor)
        q = _unit(P - Sd)
        e = E - S
        em = np.linalg.norm(e, axis=0) / au
        # ERFA ldsun-style limiter for bodies behind the solar disk
        u = erfa.ld(1.0, u.T, q.T, (e / (em * au)).T, em, 1e-6 / np.maximum(em * em, 1.0)).T
    if aberration:
        v = Ev / c                               # in units of c
        s = np.linalg.norm(E - S, axis=0) / au
        bm1 = np.sqrt(1 - (v * v).sum(0))
        u = erfa.ab(u.T, v.T, s, bm1).T
    w = np.einsum("nij,jn->in", R, u)
    ra = np.degrees(np.arctan2(w[1], w[0])) % 360
    dec = np.degrees(np.arcsin(np.clip(w[2], -1, 1)))
    ce, se = np.cos(eps), np.sin(eps)
    x, y, z = w[0], ce * w[1] + se * w[2], -se * w[1] + ce * w[2]
    lon = np.degrees(np.arctan2(y, x)) % 360
    ayan_deg = _resolve_ayanamsa(eph, ayanamsa, tt, precession, nutation, deflection, aberration, _anchors)
    if ayan_deg is not None:
        lon = (lon - ayan_deg) % 360
    lat = np.degrees(np.arcsin(np.clip(z, -1, 1)))
    if scalar:
        return Apparent(*(a[0] for a in (lon, lat, dist / au, ra, dec)))
    return Apparent(lon, lat, dist / au, ra, dec)


def longitude_speed(eph, body, tt, h=0.005, **kw):
    """d(lon)/dt in degrees/day by centred difference. Both evaluations are
    pinned to the central date's anchors (observer at tdb0, body at
    tdb0 - tau0), so the result is smooth across slice and tile boundaries
    and is available wherever apparent() is: up to the end of coverage, and
    from the start of coverage plus the light-time (minutes to hours, since
    the body is seen as it was when the light left it)."""
    if not (np.isfinite(h) and 0.0 < h <= 1.0):
        raise ValueError("h must be in (0, 1] days")
    perspective = kw.get("perspective", "geocentric")
    mode = kw.get("mode", "apparent")
    if perspective not in PERSPECTIVES:
        raise ValueError(f"perspective must be one of {PERSPECTIVES}, not {perspective!r}")
    if mode not in POSITION_MODES:
        raise ValueError(f"mode must be one of {POSITION_MODES}, not {mode!r}")
    scalar = np.ndim(tt) == 0
    tt = np.atleast_1d(np.asarray(tt, float))
    tdb0 = tt_to_tdb(tt)
    tau0 = np.zeros_like(tdb0)
    lt = False if mode == "true" else kw.get("light_time", True)
    if lt:
        if perspective in ("geocentric", "topocentric") and body != "earth":
            E0 = eph.position("earth", tdb0)
            tau0 = _light_time(eph, body, tdb0, E0)
        elif perspective == "heliocentric" and body != "sun":
            E0 = eph.position("sun", tdb0)
            tau0 = _light_time(eph, body, tdb0, E0)
        elif perspective == "barycentric":
            E0 = np.zeros((3, tdb0.size), dtype=float)
            tau0 = _light_time(eph, body, tdb0, E0)
    ut1 = kw.pop("ut1", None)
    if ut1 is not None:
        ut1_arr = np.broadcast_to(np.atleast_1d(np.asarray(ut1, float)), tt.shape)
        if not np.isfinite(ut1_arr).all():
            raise ValueError("ut1 must be finite")
        ut1_lo, ut1_hi = ut1_arr - h, ut1_arr + h
    else:
        ut1_lo = ut1_hi = None
    a = apparent(eph, body, tt - h, _anchors=(tdb0, tau0), ut1=ut1_lo, **kw).lon
    b = apparent(eph, body, tt + h, _anchors=(tdb0, tau0), ut1=ut1_hi, **kw).lon
    out = ((b - a + 180) % 360 - 180) / (2 * h)
    return out[0] if scalar else out
