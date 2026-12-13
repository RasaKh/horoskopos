# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Solar and lunar eclipse finding and Besselian fundamental-plane classification."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .apparent import apparent, npb_matrix, tt_to_tdb
from .time import tt_to_ut, ut_to_tt

R_SUN_KM = 696000.0
R_EARTH_KM = 6378.137
R_MOON_KM = 1737.4
DANJON_ENLARGEMENT = 1.02

# WGS84 Earth oblateness parameters for solar eclipse ellipsoid intersection
_F_EARTH = 1.0 / 298.257223563
_ALPHA_EARTH = 1.0 / (1.0 - _F_EARTH) ** 2 - 1.0

_GOLDEN_R = (np.sqrt(5.0) - 1.0) / 2.0


@dataclass
class Eclipse:
    kind: str                              # "solar" | "lunar"
    etype: str                             # solar: total/annular/hybrid/partial; lunar: total/partial/penumbral
    jd_ut: float
    jd_tt: float
    gamma: float
    magnitude: float
    penumbral_magnitude: float | None = None


def _geo_light_time(eph, body: str, tdb: float, n_iter: int = 4) -> np.ndarray:
    """Light-time corrected geocentric ICRF position vector (km)."""
    c = eph.clight * 86400.0
    e_pos = eph.position("earth", tdb)
    tau = 0.0
    for _ in range(n_iter):
        p_pos = eph.position(body, tdb - tau)
        tau = float(np.linalg.norm(p_pos - e_pos)) / c
    return p_pos - e_pos


def _sun_moon_eq_date(eph, tt: float) -> tuple[np.ndarray, np.ndarray]:
    """Geocentric light-time corrected (r_sun, r_moon) in true equator of date (km)."""
    tdb = float(tt_to_tdb(tt)[0])
    r_sun = _geo_light_time(eph, "sun", tdb)
    r_moon = _geo_light_time(eph, "moon", tdb)
    r_npb, _ = npb_matrix(tt)
    rot = r_npb[0]
    return rot @ r_sun, rot @ r_moon


def _solar_bessel(eph, tt: float) -> tuple[float, float, float, float, float]:
    """Return solar Besselian fundamental-plane (x, y, z [R_earth], g [km], d [rad])."""
    r_sun, r_moon = _sun_moon_eq_date(eph, tt)
    g_vec = r_sun - r_moon
    g = float(np.linalg.norm(g_vec))
    k_vec = g_vec / g
    a = float(np.arctan2(k_vec[1], k_vec[0]))
    d = float(np.arcsin(np.clip(k_vec[2], -1.0, 1.0)))
    i_vec = np.array([-np.sin(a), np.cos(a), 0.0])
    j_vec = np.cross(k_vec, i_vec)
    x = float(np.dot(r_moon, i_vec)) / R_EARTH_KM
    y = float(np.dot(r_moon, j_vec)) / R_EARTH_KM
    z = float(np.dot(r_moon, k_vec)) / R_EARTH_KM
    return x, y, z, g, d


def _apparent_eq_vec(eph, body: str, tt: float) -> tuple[np.ndarray, float]:
    """Apparent geocentric unit direction in true equator of date and distance (km)."""
    pos = apparent(eph, body, tt)
    ra_r = np.radians(float(pos.ra))
    dec_r = np.radians(float(pos.dec))
    cd = np.cos(dec_r)
    u = np.array([cd * np.cos(ra_r), cd * np.sin(ra_r), np.sin(dec_r)], dtype=float)
    return u, float(pos.dist) * eph.au


def _lunar_bessel(eph, tt: float) -> tuple[float, float, float, float]:
    """Return lunar Besselian fundamental-plane (x, y, z [R_earth], r_sun_km)."""
    u_sun, r_s = _apparent_eq_vec(eph, "sun", tt)
    u_moon, r_m = _apparent_eq_vec(eph, "moon", tt)
    r_moon = r_m * u_moon
    k_vec = -u_sun
    a = float(np.arctan2(k_vec[1], k_vec[0]))
    i_vec = np.array([-np.sin(a), np.cos(a), 0.0])
    j_vec = np.cross(k_vec, i_vec)
    x = float(np.dot(r_moon, i_vec)) / R_EARTH_KM
    y = float(np.dot(r_moon, j_vec)) / R_EARTH_KM
    z = float(np.dot(r_moon, k_vec)) / R_EARTH_KM
    return x, y, z, r_s


def _minimize_impact(fn, tt_center: float, half_window: float = 0.25, n_iter: int = 42) -> float:
    """Golden-section search for minimum of fundamental-plane distance squared."""
    lo = tt_center - half_window
    hi = tt_center + half_window
    c = hi - _GOLDEN_R * (hi - lo)
    d = lo + _GOLDEN_R * (hi - lo)
    fc = fn(c)
    fd = fn(d)
    for _ in range(n_iter):
        if fc < fd:
            hi, d, fd = d, c, fc
            c = hi - _GOLDEN_R * (hi - lo)
            fc = fn(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + _GOLDEN_R * (hi - lo)
            fd = fn(d)
    return 0.5 * (lo + hi)


def _icrf_impact_sq_solar(eph, tt: float) -> float:
    """Rotation-invariant shadow-axis impact parameter squared (R_earth^2) in ICRF."""
    tdb = float(tt_to_tdb(tt)[0])
    r_sun = _geo_light_time(eph, "sun", tdb, n_iter=2)
    r_moon = _geo_light_time(eph, "moon", tdb, n_iter=2)
    g_vec = r_sun - r_moon
    k_vec = g_vec / float(np.linalg.norm(g_vec))
    proj = float(np.dot(r_moon, k_vec))
    r2 = float(np.dot(r_moon, r_moon))
    return (r2 - proj * proj) / (R_EARTH_KM * R_EARTH_KM)


def _icrf_impact_sq_lunar(eph, tt: float) -> float:
    """Moon-to-shadow-axis distance squared (R_earth^2) using apparent Sun/Moon directions."""
    u_sun, _ = _apparent_eq_vec(eph, "sun", tt)
    u_moon, r_m = _apparent_eq_vec(eph, "moon", tt)
    r_moon = r_m * u_moon
    k_vec = -u_sun
    proj = float(np.dot(r_moon, k_vec))
    r2 = float(np.dot(r_moon, r_moon))
    return (r2 - proj * proj) / (R_EARTH_KM * R_EARTH_KM)


def classify_solar_eclipse(eph, jd_ut_new_moon: float) -> Eclipse | None:
    """Classify a solar eclipse near ``jd_ut_new_moon`` using Besselian geometry.

    Returns ``None`` if no solar eclipse occurs near the supplied epoch.
    """
    tt0 = float(ut_to_tt(float(jd_ut_new_moon)))
    tt_ge = _minimize_impact(lambda t: _icrf_impact_sq_solar(eph, t), tt0)
    x, y, z, g, d = _solar_bessel(eph, tt_ge)
    if z <= 0.0:
        return None

    m = float(np.hypot(x, y))
    sin_f1 = (R_SUN_KM + R_MOON_KM) / g
    sin_f2 = (R_SUN_KM - R_MOON_KM) / g
    cos_f1 = float(np.sqrt(1.0 - sin_f1 * sin_f1))
    cos_f2 = float(np.sqrt(1.0 - sin_f2 * sin_f2))
    tan_f1 = sin_f1 / cos_f1
    tan_f2 = sin_f2 / cos_f2

    km = R_MOON_KM / R_EARTH_KM
    l1 = z * tan_f1 + km / cos_f1
    l2 = z * tan_f2 - km / cos_f2

    sin_d = float(np.sin(d))
    cos_d = float(np.cos(d))
    qa = 1.0 + _ALPHA_EARTH * sin_d * sin_d
    qb = 2.0 * _ALPHA_EARTH * y * sin_d * cos_d
    qc = x * x + y * y * (1.0 + _ALPHA_EARTH * cos_d * cos_d) - 1.0
    disc = qb * qb - 4.0 * qa * qc

    if disc >= 0.0:
        zeta = (-qb + float(np.sqrt(disc))) / (2.0 * qa)
        cap_l1 = l1 - zeta * tan_f1
        cap_l2 = l2 - zeta * tan_f2
        if l2 > 0.0 and cap_l2 < 0.0:
            etype = "hybrid"
        elif cap_l2 < 0.0:
            etype = "total"
        else:
            etype = "annular"
        magnitude = (cap_l1 - cap_l2) / (cap_l1 + cap_l2)
    else:
        denom = float(np.sqrt(x * x + y * y * (1.0 + _ALPHA_EARTH * cos_d * cos_d)))
        rho_limb = m / denom if denom > 0.0 else 1.0
        if m < rho_limb + abs(l2):
            etype = "total" if l2 < 0.0 else "annular"
            magnitude = (l1 - l2) / (l1 + l2)
        elif m < rho_limb + l1:
            etype = "partial"
            magnitude = (rho_limb + l1 - m) / (l1 + l2)
        else:
            return None

    gamma = m if y >= 0.0 else -m
    jd_ut_ge = float(tt_to_ut(tt_ge))
    return Eclipse(
        kind="solar",
        etype=etype,
        jd_ut=jd_ut_ge,
        jd_tt=float(tt_ge),
        gamma=float(gamma),
        magnitude=float(magnitude),
        penumbral_magnitude=None,
    )


def classify_lunar_eclipse(eph, jd_ut_full_moon: float) -> Eclipse | None:
    """Classify a lunar eclipse near ``jd_ut_full_moon`` using Besselian geometry.

    Applies the 2% Danjon atmospheric enlargement to Earth's shadow radii.
    For ``total`` and ``partial`` lunar eclipses, ``magnitude`` is the umbral
    magnitude; for ``penumbral`` eclipses, ``magnitude`` equals
    ``penumbral_magnitude`` (both positive). Returns ``None`` if no eclipse occurs.
    """
    tt0 = float(ut_to_tt(float(jd_ut_full_moon)))
    tt_ge = _minimize_impact(lambda t: _icrf_impact_sq_lunar(eph, t), tt0)
    x, y, z, r_s = _lunar_bessel(eph, tt_ge)
    if z <= 0.0:
        return None

    m = float(np.hypot(x, y))
    sin_f1 = (R_SUN_KM + R_EARTH_KM) / r_s
    sin_f2 = (R_SUN_KM - R_EARTH_KM) / r_s
    cos_f1 = float(np.sqrt(1.0 - sin_f1 * sin_f1))
    cos_f2 = float(np.sqrt(1.0 - sin_f2 * sin_f2))
    tan_f1 = sin_f1 / cos_f1
    tan_f2 = sin_f2 / cos_f2

    cap_l1 = DANJON_ENLARGEMENT * (1.0 / cos_f1 + z * tan_f1)
    cap_l2 = DANJON_ENLARGEMENT * (1.0 / cos_f2 - z * tan_f2)
    km = R_MOON_KM / R_EARTH_KM

    umbral_mag = (cap_l2 + km - m) / (2.0 * km)
    penumbral_mag = (cap_l1 + km - m) / (2.0 * km)

    if umbral_mag >= 1.0:
        etype = "total"
        magnitude = umbral_mag
    elif umbral_mag > 0.0:
        etype = "partial"
        magnitude = umbral_mag
    elif penumbral_mag > 0.0:
        etype = "penumbral"
        magnitude = penumbral_mag
    else:
        return None

    gamma = m if y >= 0.0 else -m
    jd_ut_ge = float(tt_to_ut(tt_ge))
    return Eclipse(
        kind="lunar",
        etype=etype,
        jd_ut=jd_ut_ge,
        jd_tt=float(tt_ge),
        gamma=float(gamma),
        magnitude=float(magnitude),
        penumbral_magnitude=float(penumbral_mag),
    )


def _syzygy_elongation(eph, tt: np.ndarray, is_new: bool) -> tuple[np.ndarray, np.ndarray]:
    """Wrapped Sun-Moon longitude difference (deg in [-180, 180)) and Moon lat (deg)."""
    sun = apparent(eph, "sun", tt, nutation="2000b")
    moon = apparent(eph, "moon", tt, nutation="2000b")
    offset = 180.0 if is_new else 0.0
    diff = (moon.lon - sun.lon + offset) % 360.0 - 180.0
    return diff, moon.lat


def _bisect_syzygies(
    eph,
    lo_arr: np.ndarray,
    hi_arr: np.ndarray,
    is_new: bool,
    n_iter: int = 36,
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized bisection of New or Full Moon elongation crossings."""
    if lo_arr.size == 0:
        return lo_arr, lo_arr
    lo = lo_arr.copy()
    hi = hi_arr.copy()
    for _ in range(n_iter):
        mid = 0.5 * (lo + hi)
        fm, _ = _syzygy_elongation(eph, mid, is_new)
        go_right = fm < 0.0
        lo = np.where(go_right, mid, lo)
        hi = np.where(go_right, hi, mid)
    t_syz = 0.5 * (lo + hi)
    _, lat_syz = _syzygy_elongation(eph, t_syz, is_new)
    return t_syz, lat_syz


def find_eclipses(eph, jd_ut_start: float, jd_ut_end: float) -> list[Eclipse]:
    """Find and classify all solar and lunar eclipses in ``[jd_ut_start, jd_ut_end]``."""
    t_start = float(jd_ut_start)
    t_end = float(jd_ut_end)
    if not (np.isfinite(t_start) and np.isfinite(t_end)):
        raise ValueError("jd_ut_start and jd_ut_end must be finite")
    if t_end <= t_start:
        return []

    tt_start = float(ut_to_tt(t_start)) - 0.5
    tt_end = float(ut_to_tt(t_end)) + 0.5

    results: list[Eclipse] = []
    # Scan in chunks of up to 20,000 days (~55 years) at 2-day resolution
    chunk_days = 20000.0
    step = 2.0
    cur = tt_start
    while cur < tt_end:
        nxt = min(tt_end, cur + chunk_days)
        n_pts = max(2, int(np.ceil((nxt - cur) / step)) + 1)
        grid = np.linspace(cur, nxt, n_pts)
        sun = apparent(eph, "sun", grid, nutation="2000b")
        moon = apparent(eph, "moon", grid, nutation="2000b")

        diff_new = (moon.lon - sun.lon + 180.0) % 360.0 - 180.0
        diff_full = (moon.lon - sun.lon) % 360.0 - 180.0

        m_new = (diff_new[:-1] < 0.0) & (diff_new[1:] >= 0.0) & ((diff_new[1:] - diff_new[:-1]) < 180.0)
        m_full = (diff_full[:-1] < 0.0) & (diff_full[1:] >= 0.0) & ((diff_full[1:] - diff_full[:-1]) < 180.0)

        t_nm, lat_nm = _bisect_syzygies(eph, grid[:-1][m_new], grid[1:][m_new], is_new=True)
        for t_tt in t_nm[np.abs(lat_nm) < 1.8]:
            ecl = classify_solar_eclipse(eph, float(tt_to_ut(t_tt)))
            if ecl is not None and t_start <= ecl.jd_ut <= t_end:
                results.append(ecl)

        t_fm, lat_fm = _bisect_syzygies(eph, grid[:-1][m_full], grid[1:][m_full], is_new=False)
        for t_tt in t_fm[np.abs(lat_fm) < 1.8]:
            ecl = classify_lunar_eclipse(eph, float(tt_to_ut(t_tt)))
            if ecl is not None and t_start <= ecl.jd_ut <= t_end:
                results.append(ecl)

        cur = nxt

    # Deduplicate any eclipse straddling a chunk boundary (within 1 day of same kind)
    results.sort(key=lambda e: e.jd_ut)
    deduped: list[Eclipse] = []
    for ecl in results:
        if deduped and ecl.kind == deduped[-1].kind and abs(ecl.jd_ut - deduped[-1].jd_ut) < 1.0:
            continue
        deduped.append(ecl)
    return deduped
