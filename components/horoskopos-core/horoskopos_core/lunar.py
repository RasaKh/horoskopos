# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Lunar nodes and apsides (mean, true/osculating, and interpolated natural apogee)."""
from __future__ import annotations

from dataclasses import dataclass

import erfa
import numpy as np

from .apparent import DJM0, PRECESSION_MODELS, npb_matrix, tt_to_tdb
from .time import J2000, obliquity_rad

GMB_DE441_AU3_DAY2 = 0.899701139294734660e-9
_AU_KM = 149597870.7
_DAYS_PER_CENTURY = 36525.0
_MAS_TO_RAD = np.pi / (180.0 * 3600.0 * 1000.0)

# Chapront & Chapront-Touze ELP2000-82 / Simon et al. (1994) mean lunar elements
_MEAN_LUNAR_A_KM = 384747.9806743185
_MEAN_LUNAR_E = 0.054900489
_MEAN_LUNAR_I_DEG = 5.1453964
_MEAN_LUNAR_I_RAD = np.radians(_MEAN_LUNAR_I_DEG)
_MEAN_NODE_DIST_AU = (_MEAN_LUNAR_A_KM * (1.0 - _MEAN_LUNAR_E ** 2)) / _AU_KM
_MEAN_APOGEE_DIST_AU = (_MEAN_LUNAR_A_KM * (1.0 + _MEAN_LUNAR_E)) / _AU_KM

# Simon et al. (1994) / IERS Conventions 2010 / ERFA polynomial coefficients [arcsec]
_NODE_POLY_ARCSEC = (450160.398036, -6962890.5431, 7.4722, 0.007702, -0.00005939)
_PERIGEE_POLY_ARCSEC = (300071.675232, 14648449.0869, -37.1582, -0.044970, 0.00018948)

# SIMBAD / van Leeuwen (2007) ICRS J2000.0 astrometry for Spica (alpha Vir, HIP 65474)
_SPICA_J2000 = {
    "ra_deg": 201.2982473616,
    "dec_deg": -11.1613194851,
    "pm_ra_mas_yr": -42.350,
    "pm_dec_mas_yr": -30.670,
    "parallax_mas": 13.0600,
    "epoch_jd": 2451545.0,
}


@dataclass
class LunarPoint:
    lon: np.ndarray | float     # degrees, ecliptic of date (or sidereal if ayanamsa set)
    lat: np.ndarray | float     # degrees
    dist: np.ndarray | float    # AU
    speed: np.ndarray | float   # deg/day
    ra: np.ndarray | float      # degrees, true equator of date
    dec: np.ndarray | float     # degrees


def _prepare_tt(tt: float | np.ndarray) -> tuple[bool, np.ndarray]:
    scalar = np.ndim(tt) == 0
    tt_arr = np.atleast_1d(np.asarray(tt, dtype=float))
    if tt_arr.ndim != 1:
        raise ValueError("tt must be a scalar or 1D array")
    if not np.isfinite(tt_arr).all():
        raise ValueError("tt must be finite")
    return scalar, tt_arr


def _validate_h(h: float) -> float:
    hf = float(h)
    if not (np.isfinite(hf) and 0.0 < hf <= 1.0):
        raise ValueError("h must be in (0, 1] days")
    return hf


def _format_point(
    scalar: bool,
    lon: np.ndarray,
    lat: np.ndarray,
    dist: np.ndarray,
    speed: np.ndarray,
    ra: np.ndarray,
    dec: np.ndarray,
) -> LunarPoint:
    if scalar:
        return LunarPoint(
            float(lon[0]),
            float(lat[0]),
            float(dist[0]),
            float(speed[0]),
            float(ra[0]),
            float(dec[0]),
        )
    return LunarPoint(lon, lat, dist, speed, ra, dec)


def _spica_ayanamsa_deg(
    eph,
    tt_arr: np.ndarray,
    precession: str,
    nutation: str,
) -> np.ndarray:
    """Compute True Chitra Paksha ayanamsa (Spica apparent lon - 180 deg)."""
    tdb = tt_to_tdb(tt_arr)
    c = eph.clight * 86400.0
    au = eph.au
    e_pos, e_vel = eph.state("earth", tdb)
    s_pos = eph.position("sun", tdb)

    ra0 = np.radians(_SPICA_J2000["ra_deg"])
    dec0 = np.radians(_SPICA_J2000["dec_deg"])
    ca, sa = np.cos(ra0), np.sin(ra0)
    cd, sd = np.cos(dec0), np.sin(dec0)
    p0 = np.array([cd * ca, cd * sa, sd], dtype=float)[:, None]
    e_ra = np.array([-sa, ca, 0.0], dtype=float)[:, None]
    e_dec = np.array([-sd * ca, -sd * sa, cd], dtype=float)[:, None]

    dt_yr = (tdb - _SPICA_J2000["epoch_jd"]) / 365.25
    pm_vec = (
        (_SPICA_J2000["pm_ra_mas_yr"] * _MAS_TO_RAD) * e_ra
        + (_SPICA_J2000["pm_dec_mas_yr"] * _MAS_TO_RAD) * e_dec
    )
    p = p0 + pm_vec * dt_yr[None, :] - (_SPICA_J2000["parallax_mas"] * _MAS_TO_RAD) * (e_pos / au)
    u = p / np.linalg.norm(p, axis=0)

    e_vec = e_pos - s_pos
    em = np.linalg.norm(e_vec, axis=0) / au
    u = erfa.ld(1.0, u.T, u.T, (e_vec / (em * au)).T, em, 1e-6 / np.maximum(em * em, 1.0)).T

    v_c = e_vel / c
    bm1 = np.sqrt(1.0 - (v_c * v_c).sum(0))
    u = erfa.ab(u.T, v_c.T, em, bm1).T

    r_npb, eps = npb_matrix(tt_arr, precession=precession, nutation=nutation)
    w = np.einsum("nij,jn->in", r_npb, u)
    ce, se = np.cos(eps), np.sin(eps)
    x = w[0]
    y = ce * w[1] + se * w[2]
    lon = np.degrees(np.arctan2(y, x)) % 360.0
    return (lon - 180.0) % 360.0


def _resolve_ayanamsa_deg(
    ayanamsa,
    tt_arr: np.ndarray,
    precession: str,
    nutation: str,
    eph,
) -> np.ndarray | None:
    if ayanamsa is None:
        return None
    if isinstance(ayanamsa, str):
        try:
            from . import ayanamsa as ayan_mod
        except ImportError:
            ayan_mod = None
        if ayan_mod is not None and hasattr(ayan_mod, "ayanamsa_deg"):
            return np.broadcast_to(
                np.asarray(
                    ayan_mod.ayanamsa_deg(
                        ayanamsa, tt_arr, eph=eph, precession=precession, nutation=nutation
                    ),
                    dtype=float,
                ),
                tt_arr.shape,
            )
        key = ayanamsa.lower()
        if key in ("spica", "true_chitra"):
            if eph is None:
                raise ValueError("eph is required when ayanamsa is 'spica' or 'true_chitra'")
            return _spica_ayanamsa_deg(eph, tt_arr, precession, nutation)
        raise ValueError(f"unsupported ayanamsa {ayanamsa!r}")
    deg = np.broadcast_to(np.asarray(ayanamsa, dtype=float), tt_arr.shape)
    if not np.isfinite(deg).all():
        raise ValueError("ayanamsa must be finite")
    return deg


def _nutation_dpsi(tt_arr: np.ndarray, nutation: str) -> np.ndarray:
    d1, d2 = DJM0, tt_arr - DJM0
    if nutation == "2000a":
        dpsi, _ = erfa.nut06a(d1, d2)
    elif nutation == "2000b":
        dpsi, _ = erfa.nut00b(d1, d2)
    else:
        raise ValueError(f"nutation must be '2000a' or '2000b', not {nutation!r}")
    return dpsi


def _ecl_to_eq_deg(
    lon_trop_deg: np.ndarray,
    lat_deg: np.ndarray,
    eps_rad: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    lam = np.radians(lon_trop_deg)
    bet = np.radians(lat_deg)
    cb, sb = np.cos(bet), np.sin(bet)
    x = cb * np.cos(lam)
    y = cb * np.sin(lam)
    z = sb
    ce, se = np.cos(eps_rad), np.sin(eps_rad)
    wy = ce * y - se * z
    wz = se * y + ce * z
    ra = np.degrees(np.arctan2(wy, x)) % 360.0
    dec = np.degrees(np.arcsin(np.clip(wz, -1.0, 1.0)))
    return ra, dec


def _eval_poly_and_rate_deg(
    coeffs_arcsec: tuple[float, float, float, float, float],
    t_cen: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    c0, c1, c2, c3, c4 = coeffs_arcsec
    val_deg = (c0 + t_cen * (c1 + t_cen * (c2 + t_cen * (c3 + t_cen * c4)))) / 3600.0
    rate_deg_day = (c1 + t_cen * (2.0 * c2 + t_cen * (3.0 * c3 + t_cen * 4.0 * c4))) / (
        3600.0 * _DAYS_PER_CENTURY
    )
    return val_deg, rate_deg_day


def _moon_ecliptic_state(
    eph,
    tt_arr: np.ndarray,
    precession: str,
    nutation: str,
    anchor_tdb: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return Moon geocentric (r_ecl [km], v_ecl [km/day], eps [rad]) in true ecliptic of date."""
    tdb = tt_to_tdb(tt_arr)
    anc = tdb if anchor_tdb is None else anchor_tdb
    r_icrf, v_icrf = eph.state("moon", tdb, center="earth", anchor=anc)
    r_npb, eps = npb_matrix(tt_arr, precession=precession, nutation=nutation)
    r_eq = np.einsum("nij,jn->in", r_npb, r_icrf)
    v_eq = np.einsum("nij,jn->in", r_npb, v_icrf)
    ce, se = np.cos(eps), np.sin(eps)
    r_ecl = np.vstack((r_eq[0], ce * r_eq[1] + se * r_eq[2], -se * r_eq[1] + ce * r_eq[2]))
    v_ecl = np.vstack((v_eq[0], ce * v_eq[1] + se * v_eq[2], -se * v_eq[1] + ce * v_eq[2]))
    return r_ecl, v_ecl, eps


def mean_node(
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    eph=None,
) -> LunarPoint:
    """Mean ascending lunar node (Simon et al. 1994 / IERS T^4 + ERFA dpsi nutation)."""
    if precession not in PRECESSION_MODELS:
        raise ValueError(f"precession must be one of {PRECESSION_MODELS}, not {precession!r}")
    scalar, tt_arr = _prepare_tt(tt)
    tdb = tt_to_tdb(tt_arr)
    t_cen = (tdb - J2000) / _DAYS_PER_CENTURY
    omega_mean_deg, speed = _eval_poly_and_rate_deg(_NODE_POLY_ARCSEC, t_cen)
    dpsi = _nutation_dpsi(tt_arr, nutation)
    lon_trop = (omega_mean_deg + np.degrees(dpsi)) % 360.0
    lat = np.zeros_like(lon_trop)
    eps = np.atleast_1d(obliquity_rad(tt_arr, precession=precession, nutation=nutation, true=True))
    ra, dec = _ecl_to_eq_deg(lon_trop, lat, eps)

    ayan_deg = _resolve_ayanamsa_deg(ayanamsa, tt_arr, precession, nutation, eph)
    lon = (lon_trop - ayan_deg) % 360.0 if ayan_deg is not None else lon_trop
    dist = np.full_like(lon, _MEAN_NODE_DIST_AU)
    return _format_point(scalar, lon, lat, dist, speed, ra, dec)


def mean_apogee(
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    eph=None,
) -> LunarPoint:
    """Mean lunar apogee / Mean Black Moon Lilith projected from the mean lunar orbit."""
    if precession not in PRECESSION_MODELS:
        raise ValueError(f"precession must be one of {PRECESSION_MODELS}, not {precession!r}")
    scalar, tt_arr = _prepare_tt(tt)
    tdb = tt_to_tdb(tt_arr)
    t_cen = (tdb - J2000) / _DAYS_PER_CENTURY
    omega_deg, omega_rate = _eval_poly_and_rate_deg(_NODE_POLY_ARCSEC, t_cen)
    varpi_deg, varpi_rate = _eval_poly_and_rate_deg(_PERIGEE_POLY_ARCSEC, t_cen)
    u_rad = np.radians(varpi_deg + 180.0 - omega_deg)
    ci, si = np.cos(_MEAN_LUNAR_I_RAD), np.sin(_MEAN_LUNAR_I_RAD)
    su, cu = np.sin(u_rad), np.cos(u_rad)
    lam_mean_deg = (omega_deg + np.degrees(np.arctan2(su * ci, cu))) % 360.0
    lat = np.degrees(np.arcsin(np.clip(su * si, -1.0, 1.0)))
    speed = omega_rate + (ci / (1.0 - (si * su) ** 2)) * (varpi_rate - omega_rate)

    dpsi = _nutation_dpsi(tt_arr, nutation)
    lon_trop = (lam_mean_deg + np.degrees(dpsi)) % 360.0
    eps = np.atleast_1d(obliquity_rad(tt_arr, precession=precession, nutation=nutation, true=True))
    ra, dec = _ecl_to_eq_deg(lon_trop, lat, eps)

    ayan_deg = _resolve_ayanamsa_deg(ayanamsa, tt_arr, precession, nutation, eph)
    lon = (lon_trop - ayan_deg) % 360.0 if ayan_deg is not None else lon_trop
    dist = np.full_like(lon, _MEAN_APOGEE_DIST_AU)
    return _format_point(scalar, lon, lat, dist, speed, ra, dec)


def _true_node_core(
    eph,
    tt_arr: np.ndarray,
    precession: str,
    nutation: str,
    anchor_tdb: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (lon_trop_deg, dist_au, eps_rad) for osculating ascending node."""
    r_ecl, v_ecl, eps = _moon_ecliptic_state(eph, tt_arr, precession, nutation, anchor_tdb)
    mu_em = GMB_DE441_AU3_DAY2 * (eph.au ** 3)
    h_vec = np.cross(r_ecl, v_ecl, axis=0)
    lon_trop = np.degrees(np.arctan2(h_vec[0], -h_vec[1])) % 360.0

    r_norm = np.linalg.norm(r_ecl, axis=0)
    e_vec = np.cross(v_ecl, h_vec, axis=0) / mu_em - r_ecl / r_norm
    n_xy = np.hypot(h_vec[0], h_vec[1])
    n_unit = np.vstack((-h_vec[1] / n_xy, h_vec[0] / n_xy, np.zeros_like(n_xy)))
    e_cos_omega = np.sum(e_vec * n_unit, axis=0)
    p = np.sum(h_vec * h_vec, axis=0) / mu_em
    dist_au = (p / (1.0 + e_cos_omega)) / eph.au
    return lon_trop, dist_au, eps


def true_node(
    eph,
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    h: float = 0.005,
) -> LunarPoint:
    """True (osculating) ascending lunar node from DE441 Moon geocentric state."""
    hf = _validate_h(h)
    scalar, tt_arr = _prepare_tt(tt)
    tdb0 = tt_to_tdb(tt_arr)
    lon_trop, dist_au, eps = _true_node_core(eph, tt_arr, precession, nutation, anchor_tdb=tdb0)
    lat = np.zeros_like(lon_trop)
    ra, dec = _ecl_to_eq_deg(lon_trop, lat, eps)

    lon_m, _, _ = _true_node_core(eph, tt_arr - hf, precession, nutation, anchor_tdb=tdb0)
    lon_p, _, _ = _true_node_core(eph, tt_arr + hf, precession, nutation, anchor_tdb=tdb0)

    ayan_deg = _resolve_ayanamsa_deg(ayanamsa, tt_arr, precession, nutation, eph)
    if ayan_deg is not None:
        lon = (lon_trop - ayan_deg) % 360.0
        if isinstance(ayanamsa, str):
            ay_m = _resolve_ayanamsa_deg(ayanamsa, tt_arr - hf, precession, nutation, eph)
            ay_p = _resolve_ayanamsa_deg(ayanamsa, tt_arr + hf, precession, nutation, eph)
            lon_m = (lon_m - ay_m) % 360.0
            lon_p = (lon_p - ay_p) % 360.0
    else:
        lon = lon_trop
    speed = ((lon_p - lon_m + 180.0) % 360.0 - 180.0) / (2.0 * hf)
    return _format_point(scalar, lon, lat, dist_au, speed, ra, dec)


def _true_apogee_core(
    eph,
    tt_arr: np.ndarray,
    precession: str,
    nutation: str,
    anchor_tdb: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return (lon_trop_deg, lat_deg, dist_au, eps_rad) for osculating apogee."""
    r_ecl, v_ecl, eps = _moon_ecliptic_state(eph, tt_arr, precession, nutation, anchor_tdb)
    mu_em = GMB_DE441_AU3_DAY2 * (eph.au ** 3)
    h_vec = np.cross(r_ecl, v_ecl, axis=0)
    r_norm = np.linalg.norm(r_ecl, axis=0)
    v_sq = np.sum(v_ecl * v_ecl, axis=0)
    e_vec = np.cross(v_ecl, h_vec, axis=0) / mu_em - r_ecl / r_norm
    e_mag = np.linalg.norm(e_vec, axis=0)

    u_ap = -e_vec / e_mag
    lon_trop = np.degrees(np.arctan2(u_ap[1], u_ap[0])) % 360.0
    lat = np.degrees(np.arcsin(np.clip(u_ap[2], -1.0, 1.0)))

    sma = 1.0 / (2.0 / r_norm - v_sq / mu_em)
    dist_au = (sma * (1.0 + e_mag)) / eph.au
    return lon_trop, lat, dist_au, eps


def true_apogee(
    eph,
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    h: float = 0.005,
) -> LunarPoint:
    """True (osculating) lunar apogee from DE441 Moon geocentric state."""
    hf = _validate_h(h)
    scalar, tt_arr = _prepare_tt(tt)
    tdb0 = tt_to_tdb(tt_arr)
    lon_trop, lat, dist_au, eps = _true_apogee_core(
        eph, tt_arr, precession, nutation, anchor_tdb=tdb0
    )
    ra, dec = _ecl_to_eq_deg(lon_trop, lat, eps)

    lon_m, _, _, _ = _true_apogee_core(eph, tt_arr - hf, precession, nutation, anchor_tdb=tdb0)
    lon_p, _, _, _ = _true_apogee_core(eph, tt_arr + hf, precession, nutation, anchor_tdb=tdb0)

    ayan_deg = _resolve_ayanamsa_deg(ayanamsa, tt_arr, precession, nutation, eph)
    if ayan_deg is not None:
        lon = (lon_trop - ayan_deg) % 360.0
        if isinstance(ayanamsa, str):
            ay_m = _resolve_ayanamsa_deg(ayanamsa, tt_arr - hf, precession, nutation, eph)
            ay_p = _resolve_ayanamsa_deg(ayanamsa, tt_arr + hf, precession, nutation, eph)
            lon_m = (lon_m - ay_m) % 360.0
            lon_p = (lon_p - ay_p) % 360.0
    else:
        lon = lon_trop
    speed = ((lon_p - lon_m + 180.0) % 360.0 - 180.0) / (2.0 * hf)
    return _format_point(scalar, lon, lat, dist_au, speed, ra, dec)


def _find_apogee_brackets(t_grid: np.ndarray, rv: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Find sign-change brackets (a, b) for true apogees (r . v crossing positive to negative)."""
    cross = (rv[:-1] > 0.0) & (rv[1:] <= 0.0)
    idx = np.where(cross)[0]
    return t_grid[idx], t_grid[idx + 1]


def _bisect_apogees(
    eph,
    a: np.ndarray,
    b: np.ndarray,
    n_iter: int = 42,
) -> np.ndarray:
    """Vectorized bisection of r . v = 0 (+ to -) on Moon geocentric state."""
    lo = a.copy()
    hi = b.copy()
    for _ in range(n_iter):
        mid = 0.5 * (lo + hi)
        r_m, v_m = eph.state("moon", tt_to_tdb(mid), center="earth")
        fm = np.einsum("ij,ij->j", r_m, v_m)
        go_right = fm > 0.0
        lo = np.where(go_right, mid, lo)
        hi = np.where(go_right, hi, mid)
    return 0.5 * (lo + hi)


def _apogee_elements(
    eph,
    t_aps: np.ndarray,
    precession: str,
    nutation: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (lon_deg, lat_deg, apogee_dist_au) at exact true apogee epochs."""
    r_ecl, _, _ = _moon_ecliptic_state(eph, t_aps, precession, nutation)
    r_norm = np.linalg.norm(r_ecl, axis=0)
    u_vec = r_ecl / r_norm[None, :]
    lon_deg = np.degrees(np.arctan2(u_vec[1], u_vec[0])) % 360.0
    lat_deg = np.degrees(np.arcsin(np.clip(u_vec[2], -1.0, 1.0)))
    dist_au = r_norm / eph.au
    return lon_deg, lat_deg, dist_au


def _fit_nat_spline_4(tk: np.ndarray, yk: np.ndarray) -> np.ndarray:
    """Solve natural cubic spline second derivatives M (shape (N, 4), M[:,0]=M[:,3]=0)."""
    h0 = tk[:, 1] - tk[:, 0]
    h1 = tk[:, 2] - tk[:, 1]
    h2 = tk[:, 3] - tk[:, 2]
    a11 = 2.0 * (h0 + h1)
    a12 = h1
    a22 = 2.0 * (h1 + h2)
    b1 = 6.0 * ((yk[:, 2] - yk[:, 1]) / h1 - (yk[:, 1] - yk[:, 0]) / h0)
    b2 = 6.0 * ((yk[:, 3] - yk[:, 2]) / h2 - (yk[:, 2] - yk[:, 1]) / h1)
    det = a11 * a22 - a12 * a12
    m = np.zeros_like(yk)
    m[:, 1] = (b1 * a22 - b2 * a12) / det
    m[:, 2] = (a11 * b2 - a12 * b1) / det
    return m


def _eval_nat_spline_4(
    tk: np.ndarray,
    yk: np.ndarray,
    m: np.ndarray,
    t_eval: np.ndarray,
) -> np.ndarray:
    """Evaluate 4-knot natural cubic spline at vectorized ``t_eval`` (shape (N,))."""
    seg = np.where(t_eval < tk[:, 1], 0, np.where(t_eval <= tk[:, 2], 1, 2))
    idx = np.arange(tk.shape[0])
    t0 = tk[idx, seg]
    t1 = tk[idx, seg + 1]
    hi = t1 - t0
    a = (t1 - t_eval) / hi
    b = (t_eval - t0) / hi
    return (
        a * yk[idx, seg]
        + b * yk[idx, seg + 1]
        + ((a ** 3 - a) * m[idx, seg] + (b ** 3 - b) * m[idx, seg + 1]) * (hi ** 2) / 6.0
    )


def interpolated_apogee(
    eph,
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa=None,
    h: float = 0.005,
) -> LunarPoint:
    """Natural (interpolated) lunar apogee via natural cubic spline over 4 bracketing true apogees."""
    hf = _validate_h(h)
    scalar, tt_arr = _prepare_tt(tt)
    n = tt_arr.size

    # Use a single contiguous scan when dates span <= 200 days; otherwise batch per-date windows.
    # +-70 days guarantees 2 true apogees (~27.55d spacing) before and 2 after any target date.
    if float(tt_arr.max() - tt_arr.min()) <= 200.0:
        t_grid = np.arange(float(tt_arr.min()) - 70.0, float(tt_arr.max()) + 70.5, 0.5)
        r_g, v_g = eph.state("moon", tt_to_tdb(t_grid), center="earth")
        rv_g = np.einsum("ij,ij->j", r_g, v_g)
        a_b, b_b = _find_apogee_brackets(t_grid, rv_g)
        t_all = _bisect_apogees(eph, a_b, b_b)
        lon_all, lat_all, dist_all = _apogee_elements(eph, t_all, precession, nutation)

        pos = np.searchsorted(t_all, tt_arr, side="right")
        if np.any(pos < 2) or np.any(pos + 2 > len(t_all)):
            raise RuntimeError("failed to find 4 bracketing lunar apogees within scan window")
        sel = pos[:, None] + np.array([-2, -1, 0, 1], dtype=np.intp)[None, :]
        tk = t_all[sel]
        lon_k = lon_all[sel]
        lat_k = lat_all[sel]
        dist_k = dist_all[sel]
    else:
        rel_grid = np.linspace(-70.0, 70.0, 281)
        tk = np.empty((n, 4), dtype=float)
        chunk = 256
        for s0 in range(0, n, chunk):
            s1 = min(n, s0 + chunk)
            sub = tt_arr[s0:s1]
            m = sub.size
            grid = sub[:, None] + rel_grid[None, :]
            r_g, v_g = eph.state("moon", tt_to_tdb(grid.ravel()), center="earth")
            rv_g = np.einsum("ij,ij->j", r_g, v_g).reshape(m, rel_grid.size)
            a_list, b_list = [], []
            for j in range(m):
                a_j, b_j = _find_apogee_brackets(grid[j], rv_g[j])
                # Bisect only the 4 bracketing true apogees for sub[j]
                t_approx = 0.5 * (a_j + b_j)
                p_j = int(np.searchsorted(t_approx, sub[j], side="right"))
                if p_j < 2 or p_j + 2 > len(t_approx):
                    raise RuntimeError("failed to find 4 bracketing lunar apogees within scan window")
                sl = slice(p_j - 2, p_j + 2)
                a_list.append(a_j[sl])
                b_list.append(b_j[sl])
            a_flat = np.concatenate(a_list)
            b_flat = np.concatenate(b_list)
            t_exact = _bisect_apogees(eph, a_flat, b_flat)
            tk[s0:s1] = t_exact.reshape(m, 4)

        lon_flat, lat_flat, dist_flat = _apogee_elements(
            eph, tk.ravel(), precession, nutation
        )
        lon_k = lon_flat.reshape(n, 4)
        lat_k = lat_flat.reshape(n, 4)
        dist_k = dist_flat.reshape(n, 4)

    lon_unw = np.degrees(np.unwrap(np.radians(lon_k), axis=1))
    m_lon = _fit_nat_spline_4(tk, lon_unw)
    m_lat = _fit_nat_spline_4(tk, lat_k)
    m_dist = _fit_nat_spline_4(tk, dist_k)

    lon_trop = _eval_nat_spline_4(tk, lon_unw, m_lon, tt_arr) % 360.0
    lat = _eval_nat_spline_4(tk, lat_k, m_lat, tt_arr)
    dist = _eval_nat_spline_4(tk, dist_k, m_dist, tt_arr)

    eps = np.atleast_1d(obliquity_rad(tt_arr, precession=precession, nutation=nutation, true=True))
    ra, dec = _ecl_to_eq_deg(lon_trop, lat, eps)

    lon_m = _eval_nat_spline_4(tk, lon_unw, m_lon, tt_arr - hf) % 360.0
    lon_p = _eval_nat_spline_4(tk, lon_unw, m_lon, tt_arr + hf) % 360.0

    ayan_deg = _resolve_ayanamsa_deg(ayanamsa, tt_arr, precession, nutation, eph)
    if ayan_deg is not None:
        lon = (lon_trop - ayan_deg) % 360.0
        if isinstance(ayanamsa, str):
            ay_m = _resolve_ayanamsa_deg(ayanamsa, tt_arr - hf, precession, nutation, eph)
            ay_p = _resolve_ayanamsa_deg(ayanamsa, tt_arr + hf, precession, nutation, eph)
            lon_m = (lon_m - ay_m) % 360.0
            lon_p = (lon_p - ay_p) % 360.0
    else:
        lon = lon_trop

    speed = ((lon_p - lon_m + 180.0) % 360.0 - 180.0) / (2.0 * hf)
    return _format_point(scalar, lon, lat, dist, speed, ra, dec)
