# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Clean-room astrological angles, 26 house systems, and direction-aware house placement."""
from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import erfa
import numpy as np

from . import apparent as _apparent
from . import ayanamsa as _ayanamsa
from . import time as _time

HOUSE_SYSTEMS: dict[str, str] = {
    "A": "Equal (Asc)",
    "B": "Alcabitius",
    "C": "Campanus",
    "D": "Equal (MC)",
    "E": "Equal (Asc)",
    "F": "Carter poli-equatorial",
    "G": "Gauquelin sectors (36)",
    "H": "Horizontal / azimuthal",
    "I": "Sunshine (Makransky)",
    "i": "Sunshine (Treindl)",
    "J": "Savard-A",
    "K": "Koch",
    "L": "Pullen SD",
    "M": "Morinus",
    "N": "Equal (0 Aries)",
    "O": "Porphyry",
    "P": "Placidus",
    "Q": "Pullen SR",
    "R": "Regiomontanus",
    "S": "Sripati",
    "T": "Polich/Page (topocentric)",
    "U": "Krusinski-Pisa-Goelzer",
    "V": "Vehlow equal",
    "W": "Whole sign",
    "X": "Axial rotation / meridian",
    "Y": "APC",
}

_AU_PER_DAY_LIGHT_SPEED = 173.14463267424034  # c in AU/day (IAU 2009)
_PLACIDUS_TOL_RAD = math.radians(1e-12)
_CUSP_MATCH_TOL_DEG = 1e-11
_WINDING_TOL_DEG = 1e-6


class PolarHousesError(ValueError):
    """Raised when a house system or angle is undefined at the given latitude and moment."""


@dataclass(frozen=True)
class HousesResult:
    """Computed house cusps and primary chart angles (all longitudes in ``[0, 360)`` deg)."""

    cusps: tuple[float, ...]
    asc: float
    mc: float
    armc: float
    vertex: float
    east_point: float
    dsc: float
    ic: float
    system: str

    @property
    def angles(self) -> dict[str, float]:
        """Primary angles dictionary keyed by standard chart names."""
        return {
            "ASC": self.asc,
            "MC": self.mc,
            "ARMC": self.armc,
            "Vertex": self.vertex,
            "East Point": self.east_point,
            "DSC": self.dsc,
            "IC": self.ic,
        }


def _norm360(deg: float) -> float:
    val = deg % 360.0
    return 0.0 if val == 360.0 else val


def _validate_inputs(tt: float, ut1: float, lat_deg: float, lon_deg: float) -> tuple[float, float, float, float]:
    tt_f = float(tt)
    ut1_f = float(ut1)
    lat_f = float(lat_deg)
    lon_f = float(lon_deg)
    if not (math.isfinite(tt_f) and math.isfinite(ut1_f) and math.isfinite(lat_f) and math.isfinite(lon_f)):
        raise ValueError("tt, ut1, lat_deg, and lon_deg must be finite scalars")
    if not (-90.0 <= lat_f <= 90.0):
        raise ValueError(f"lat_deg must be in [-90, 90], got {lat_f}")
    return tt_f, ut1_f, lat_f, lon_f


def _resolve_ayanamsa_offset(
    ayanamsa: str | float | int | None,
    tt: float,
    precession: str,
    nutation: str,
    eph,
) -> float | None:
    if ayanamsa is None:
        return None
    if isinstance(ayanamsa, str):
        return float(
            _ayanamsa.ayanamsa_deg(
                ayanamsa,
                tt,
                eph=eph,
                precession=precession,
                nutation=nutation,
            )
        )
    val = float(ayanamsa)
    if not math.isfinite(val):
        raise ValueError("ayanamsa must be finite")
    return val


def _pi_mer(alpha_rad: float, cos_eps: float) -> float:
    """Project equatorial Right Ascension along a celestial meridian onto the ecliptic (deg)."""
    return _norm360(math.degrees(math.atan2(math.sin(alpha_rad), math.cos(alpha_rad) * cos_eps)))


def _lon_to_ra_rad(lon_deg: float, cos_eps: float) -> float:
    """Right Ascension (rad in ``[0, 2*pi)``) of an ecliptic point at ``lon_deg``."""
    lam = math.radians(lon_deg)
    return math.atan2(math.sin(lam) * cos_eps, math.cos(lam)) % (2.0 * math.pi)


def _master_cusp(
    theta: float,
    sin_phi: float,
    cos_phi: float,
    sin_eps: float,
    cos_eps: float,
    h_rad: float,
    pole_scale: float | None = None,
) -> float:
    """Pole-safe N-S horizon great-circle ecliptic intersection for equatorial offset ``h_rad``."""
    pole_factor = math.sin(h_rad) if pole_scale is None else pole_scale
    y = cos_phi * math.sin(theta + h_rad)
    x = cos_phi * math.cos(theta + h_rad) * cos_eps - pole_factor * sin_phi * sin_eps
    return _norm360(math.degrees(math.atan2(y, x)))


def _prime_vertical_cusp(
    sin_d: float,
    cos_d: float,
    sin_theta: float,
    cos_theta: float,
    sin_phi: float,
    cos_phi: float,
    sin_eps: float,
    cos_eps: float,
) -> float:
    """Pole-safe ecliptic intersection for Campanus / Savard-A Prime Vertical angle ``D``."""
    y = sin_d * cos_phi * cos_theta + cos_d * sin_theta
    x = -((sin_d * cos_phi * sin_theta - cos_d * cos_theta) * cos_eps + sin_d * sin_phi * sin_eps)
    return _norm360(math.degrees(math.atan2(y, x)))


def _symmetric_cusps(half_cusps: dict[int, float]) -> tuple[float, ...]:
    """Expand 6 cusps ``{10, 11, 12, 1, 2, 3}`` (or any 6 opposite pairs) to 12 cusps."""
    cusps = [0.0] * 12
    for k, val in half_cusps.items():
        cusps[k - 1] = val
        cusps[(k - 1 + 6) % 12] = _norm360(val + 180.0)
    return tuple(cusps)


def _rotate_polar_hemisphere(cusps: tuple[float, ...], s_east: float) -> tuple[float, ...]:
    """Swap houses 1..6 and 7..12 when polar eastern inversion places raw H=90 at DSC."""
    if s_east >= 0.0:
        return cusps
    return tuple(cusps[(i + 6) % 12] for i in range(12))


def _solve_placidus_ra(base_rad: float, coeff: float, k_tphi_teps: float, init_rad: float) -> float:
    """Solve ``alpha = base + coeff * arcsin(k * sin(alpha))`` via damped Newton-Raphson."""
    alpha = init_rad
    for _ in range(64):
        sin_a = math.sin(alpha)
        arg = k_tphi_teps * sin_a
        if abs(arg) >= 1.0:
            raise PolarHousesError("Placidus/Gauquelin semi-arc is undefined inside the polar circle")
        f_val = alpha - base_rad - coeff * math.asin(arg)
        if abs(f_val) < _PLACIDUS_TOL_RAD:
            return alpha
        denom_sqrt = math.sqrt(max(1e-30, 1.0 - arg * arg))
        f_prime = 1.0 - coeff * (k_tphi_teps * math.cos(alpha)) / denom_sqrt
        if abs(f_prime) > 1e-9:
            step = f_val / f_prime
            # Clamp step to maintain monotonic basin stability near |k| -> 1.
            if abs(step) > 0.5:
                step = math.copysign(0.5, step)
            alpha -= step
        else:
            alpha = base_rad + coeff * math.asin(arg)
    return alpha


def _sun_declination_rad(tt: float, precession: str, nutation: str, eph) -> float:
    """True-equator-of-date solar declination (radians), using ``eph`` or ERFA ``epv00``."""
    if eph is not None:
        dec_deg = float(
            _apparent.apparent(eph, "sun", tt, precession=precession, nutation=nutation).dec
        )
        return math.radians(dec_deg)
    tdb = float(_apparent.tt_to_tdb(np.array([tt], dtype=float))[0])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        (ph, vh), _ = erfa.epv00(_apparent.DJM0, tdb - _apparent.DJM0)
    dist_au = float(np.linalg.norm(ph))
    u = -ph / dist_au
    v = vh / _AU_PER_DAY_LIGHT_SPEED
    bm1 = math.sqrt(max(0.0, 1.0 - float(np.dot(v, v))))
    u_ab = erfa.ab(u, v, dist_au, bm1)
    r_npb, _ = _apparent.npb_matrix(tt, precession=precession, nutation=nutation)
    w = r_npb[0] @ u_ab
    return math.asin(float(np.clip(w[2], -1.0, 1.0)))


def _compute_geometry(
    tt: float,
    ut1: float,
    lat_deg: float,
    lon_deg: float,
    precession: str,
    nutation: str,
) -> dict[str, float]:
    gast = float(_time.gast_rad(tt, ut1, precession=precession, nutation=nutation))
    eps = float(_time.obliquity_rad(tt, precession=precession, nutation=nutation, true=True))
    theta = (gast + math.radians(lon_deg)) % (2.0 * math.pi)
    phi = math.radians(lat_deg)

    sin_phi, cos_phi = math.sin(phi), math.cos(phi)
    sin_eps, cos_eps = math.sin(eps), math.cos(eps)
    sin_t, cos_t = math.sin(theta), math.cos(theta)

    armc = _norm360(math.degrees(theta))
    mc = _pi_mer(theta, cos_eps)
    ic = _norm360(mc + 180.0)

    # Convention A (Eastern-Horizon ASC Priority): flip by 180 deg when raw node is western.
    y_asc = cos_phi * cos_t
    x_asc = -(cos_phi * sin_t * cos_eps + sin_phi * sin_eps)
    if abs(y_asc) < 1e-15 and abs(x_asc) < 1e-15:
        raise PolarHousesError("Ascendant undefined: horizon coincides with ecliptic (Z = +-K)")
    asc_raw = _norm360(math.degrees(math.atan2(y_asc, x_asc)))
    s_east = cos_phi * cos_eps + sin_phi * sin_eps * sin_t
    asc = asc_raw if s_east >= 0.0 else _norm360(asc_raw + 180.0)
    dsc = _norm360(asc + 180.0)

    east_point = _norm360(math.degrees(math.atan2(cos_t, -sin_t * cos_eps)))

    # Pole- and equator-safe Vertex: multiply cot(phi) form by |sin(phi)| >= 0.
    abs_sphi = abs(sin_phi)
    sign_phi = 1.0 if sin_phi >= 0.0 else -1.0
    y_vx = -abs_sphi * cos_t
    x_vx = abs_sphi * sin_t * cos_eps - sign_phi * cos_phi * sin_eps
    vx_raw = _norm360(math.degrees(math.atan2(y_vx, x_vx)))
    w_check = abs_sphi * cos_eps - sign_phi * cos_phi * sin_eps * sin_t
    vertex = vx_raw if w_check >= 0.0 else _norm360(vx_raw + 180.0)

    return {
        "theta": theta,
        "phi": phi,
        "eps": eps,
        "sin_phi": sin_phi,
        "cos_phi": cos_phi,
        "sin_eps": sin_eps,
        "cos_eps": cos_eps,
        "sin_t": sin_t,
        "cos_t": cos_t,
        "s_east": s_east,
        "armc": armc,
        "mc": mc,
        "ic": ic,
        "asc": asc,
        "dsc": dsc,
        "east_point": east_point,
        "vertex": vertex,
    }


def angles(
    tt: float,
    ut1: float,
    lat_deg: float,
    lon_deg: float,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa: str | float | int | None = None,
    eph=None,
) -> dict[str, float]:
    """Compute primary chart angles (``ASC``, ``MC``, ``ARMC``, ``Vertex``, ``East Point``, ``DSC``, ``IC``)."""
    tt_f, ut1_f, lat_f, lon_f = _validate_inputs(tt, ut1, lat_deg, lon_deg)
    ayan_deg = _resolve_ayanamsa_offset(ayanamsa, tt_f, precession, nutation, eph)
    geom = _compute_geometry(tt_f, ut1_f, lat_f, lon_f, precession, nutation)
    shift = 0.0 if ayan_deg is None else ayan_deg
    return {
        "ASC": _norm360(geom["asc"] - shift),
        "MC": _norm360(geom["mc"] - shift),
        "ARMC": geom["armc"],
        "Vertex": _norm360(geom["vertex"] - shift),
        "East Point": _norm360(geom["east_point"] - shift),
        "DSC": _norm360(geom["dsc"] - shift),
        "IC": _norm360(geom["ic"] - shift),
    }


def _porphyry_cusps(asc: float, mc: float, dsc: float, ic: float) -> tuple[float, ...]:
    q1 = _norm360(asc - mc)
    q2 = _norm360(ic - asc)
    return _symmetric_cusps({
        10: mc,
        11: _norm360(mc + q1 / 3.0),
        12: _norm360(mc + 2.0 * q1 / 3.0),
        1: asc,
        2: _norm360(asc + q2 / 3.0),
        3: _norm360(asc + 2.0 * q2 / 3.0),
    })


def _pullen_sd_cusps(asc: float, mc: float) -> tuple[float, ...]:
    q_east = _norm360(asc - mc)
    q = min(q_east, 180.0 - q_east)
    n = (90.0 - q) / 4.0
    x = (q - 30.0) / 2.0
    if q_east <= 90.0:
        c11 = _norm360(mc + x + n)
        c12 = _norm360(c11 + x)
        c2 = _norm360(asc + x + 3.0 * n)
        c3 = _norm360(c2 + x + 4.0 * n)
    else:
        c11 = _norm360(mc + x + 3.0 * n)
        c12 = _norm360(c11 + x + 4.0 * n)
        c2 = _norm360(asc + x + n)
        c3 = _norm360(c2 + x)
    return _symmetric_cusps({10: mc, 11: c11, 12: c12, 1: asc, 2: c2, 3: c3})


def _pullen_sr_cusps(asc: float, mc: float) -> tuple[float, ...]:
    q_east = _norm360(asc - mc)
    q = min(q_east, 180.0 - q_east)
    if q <= 0.0:
        x, r = 0.0, 1.0
    else:
        target = (180.0 - q) / q
        lo, hi = 1.0, max(2.0, target + 2.0)
        while (hi ** 3 * (2.0 + hi)) / (2.0 * hi + 1.0) < target:
            hi *= 2.0
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if (mid ** 3 * (2.0 + mid)) / (2.0 * mid + 1.0) < target:
                lo = mid
            else:
                hi = mid
        r = 0.5 * (lo + hi)
        x = q / (2.0 * r + 1.0)
    if q_east <= 90.0:
        c11 = _norm360(mc + r * x)
        c12 = _norm360(c11 + x)
        c2 = _norm360(asc + x * (r ** 3))
        c3 = _norm360(c2 + x * (r ** 4))
    else:
        c11 = _norm360(mc + x * (r ** 3))
        c12 = _norm360(c11 + x * (r ** 4))
        c2 = _norm360(asc + r * x)
        c3 = _norm360(c2 + x)
    return _symmetric_cusps({10: mc, 11: c11, 12: c12, 1: asc, 2: c2, 3: c3})


def _placidus_or_gauquelin_k(geom: dict[str, float]) -> float:
    cos_phi, sin_phi = geom["cos_phi"], geom["sin_phi"]
    cos_eps, sin_eps = geom["cos_eps"], geom["sin_eps"]
    if abs(cos_phi) < 1e-15 or abs(cos_eps) < 1e-15:
        raise PolarHousesError("Placidus/Gauquelin undefined at geographic pole")
    k = (sin_phi / cos_phi) * (sin_eps / cos_eps)
    if abs(k) >= 1.0:
        raise PolarHousesError(
            f"Placidus/Gauquelin undefined inside polar circle (|tan(phi)*tan(eps)|={abs(k):.6f} >= 1)"
        )
    return k


def _compute_tropical_cusps(
    system: str,
    geom: dict[str, float],
    tt: float,
    precession: str,
    nutation: str,
    eph,
) -> tuple[float, ...]:
    theta = geom["theta"]
    sin_phi, cos_phi = geom["sin_phi"], geom["cos_phi"]
    sin_eps, cos_eps = geom["sin_eps"], geom["cos_eps"]
    sin_t, cos_t = geom["sin_t"], geom["cos_t"]
    s_east = geom["s_east"]
    asc, mc, dsc, ic = geom["asc"], geom["mc"], geom["dsc"], geom["ic"]

    if system in ("A", "E"):
        return tuple(_norm360(asc + 30.0 * k) for k in range(12))
    if system == "D":
        return tuple(_norm360(mc + 30.0 * (k - 9)) for k in range(12))
    if system == "N":
        return tuple(30.0 * k for k in range(12))
    if system == "V":
        return tuple(_norm360(asc - 15.0 + 30.0 * k) for k in range(12))
    if system == "W":
        c1 = 30.0 * math.floor(asc / 30.0)
        return tuple(_norm360(c1 + 30.0 * k) for k in range(12))
    if system == "M":
        return tuple(
            _norm360(
                math.degrees(
                    math.atan2(
                        math.sin(theta + math.radians(30.0 * (k - 10))) * cos_eps,
                        math.cos(theta + math.radians(30.0 * (k - 10))),
                    )
                )
            )
            for k in range(1, 13)
        )
    if system == "X":
        return tuple(_pi_mer(theta + math.radians(30.0 * (k - 10)), cos_eps) for k in range(1, 13))
    if system == "O":
        return _porphyry_cusps(asc, mc, dsc, ic)
    if system == "S":
        m = _porphyry_cusps(asc, mc, dsc, ic)
        return tuple(_norm360(m[(i - 1) % 12] + 0.5 * _norm360(m[i] - m[(i - 1) % 12])) for i in range(12))
    if system == "L":
        return _pullen_sd_cusps(asc, mc)
    if system == "Q":
        return _pullen_sr_cusps(asc, mc)
    if system == "F":
        ra_asc = _lon_to_ra_rad(asc, cos_eps)
        return tuple(_pi_mer(ra_asc + math.radians(30.0 * k), cos_eps) for k in range(12))
    if system == "B":
        ra_asc = _lon_to_ra_rad(asc, cos_eps)
        t_above = (ra_asc - theta) % (2.0 * math.pi)
        t_below = ((theta + math.pi) - ra_asc) % (2.0 * math.pi)
        return _symmetric_cusps({
            10: _pi_mer(theta, cos_eps),
            11: _pi_mer(theta + t_above / 3.0, cos_eps),
            12: _pi_mer(theta + 2.0 * t_above / 3.0, cos_eps),
            1: _pi_mer(ra_asc, cos_eps),
            2: _pi_mer(ra_asc + t_below / 3.0, cos_eps),
            3: _pi_mer(ra_asc + 2.0 * t_below / 3.0, cos_eps),
        })
    if system == "C":
        half = {
            k: _prime_vertical_cusp(
                math.sin(math.radians(30.0 * (k - 10))),
                math.cos(math.radians(30.0 * (k - 10))),
                sin_t, cos_t, sin_phi, cos_phi, sin_eps, cos_eps,
            )
            for k in (10, 11, 12, 1, 2, 3)
        }
        return _rotate_polar_hemisphere(_symmetric_cusps(half), s_east)
    if system == "J":
        m_map = {10: 1.0, 11: 2.0 / 3.0, 12: 1.0 / 3.0, 1: 0.0, 2: -1.0 / 3.0, 3: -2.0 / 3.0}
        half = {}
        for k, mk in m_map.items():
            cos_d = math.sin(mk * geom["phi"]) / sin_phi if abs(sin_phi) > 1e-12 else mk
            sin_d = math.sqrt(max(0.0, 1.0 - cos_d * cos_d))
            half[k] = _prime_vertical_cusp(
                sin_d, cos_d, sin_t, cos_t, sin_phi, cos_phi, sin_eps, cos_eps
            )
        return _rotate_polar_hemisphere(_symmetric_cusps(half), s_east)
    if system == "R":
        half = {
            k: _master_cusp(theta, sin_phi, cos_phi, sin_eps, cos_eps, math.radians(30.0 * (k - 10)))
            for k in (10, 11, 12, 1, 2, 3)
        }
        return _rotate_polar_hemisphere(_symmetric_cusps(half), s_east)
    if system == "T":
        c_map = {10: 0.0, 11: 1.0 / 3.0, 12: 2.0 / 3.0, 1: 1.0, 2: 2.0 / 3.0, 3: 1.0 / 3.0}
        half = {
            k: _master_cusp(
                theta, sin_phi, cos_phi, sin_eps, cos_eps, math.radians(30.0 * (k - 10)), pole_scale=ck
            )
            for k, ck in c_map.items()
        }
        return _rotate_polar_hemisphere(_symmetric_cusps(half), s_east)
    if system == "H":
        sigma = 1.0 if sin_phi >= 0.0 else -1.0
        half = {}
        for k in (10, 11, 12, 1, 2, 3):
            az = math.radians(30.0 * (k - 10))
            sa, ca = math.sin(az), math.cos(az)
            ux = ca * sin_t + sa * abs(sin_phi) * cos_t
            uy = -ca * cos_t + sa * abs(sin_phi) * sin_t
            uz = -sigma * sa * cos_phi
            half[k] = _norm360(math.degrees(math.atan2(ux, -(uy * cos_eps + uz * sin_eps))))
        return _symmetric_cusps(half)
    if system == "U":
        lam_a = math.radians(asc)
        ax, ay, az = math.cos(lam_a), math.sin(lam_a) * cos_eps, math.sin(lam_a) * sin_eps
        zx, zy = cos_phi * cos_t, cos_phi * sin_t
        psi_deg = (0, 330, 300, 270, 240, 210, 180, 150, 120, 90, 60, 30)
        cusps = []
        for pdeg in psi_deg:
            psi = math.radians(pdeg)
            cp, sp = math.cos(psi), math.sin(psi)
            px = cp * ax + sp * zx
            py = cp * ay + sp * zy
            cusps.append(_norm360(math.degrees(math.atan2(py, px * cos_eps))))
        return tuple(cusps)
    if system == "K":
        if abs(cos_phi) < 1e-15:
            raise PolarHousesError("Koch houses undefined at exact geographic pole")
        tan_phi = sin_phi / cos_phi
        tan_eps = sin_eps / cos_eps
        dec_mc = math.asin(max(-1.0, min(1.0, math.sin(math.radians(mc)) * sin_eps)))
        val = tan_phi * math.tan(dec_mc)
        if abs(val) >= 1.0:
            raise PolarHousesError(
                f"Koch houses undefined when MC is circumpolar (|tan(phi)*tan(dec_MC)|={abs(val):.6f} >= 1)"
            )
        dsa_mc = 0.5 * math.pi + math.asin(val)
        dx = dsa_mc / 3.0

        def _asc_at(th: float) -> float:
            return _norm360(
                math.degrees(math.atan2(math.cos(th), -(math.sin(th) * cos_eps + tan_phi * sin_eps)))
            )

        return _symmetric_cusps({
            10: mc,
            11: _asc_at(theta - 2.0 * dx),
            12: _asc_at(theta - dx),
            1: asc,
            2: _asc_at(theta + dx),
            3: _asc_at(theta + 2.0 * dx),
        })
    if system == "P":
        k_val = _placidus_or_gauquelin_k(geom)
        a11 = _solve_placidus_ra(theta + math.radians(30.0), 1.0 / 3.0, k_val, theta + math.radians(30.0))
        a12 = _solve_placidus_ra(theta + math.radians(60.0), 2.0 / 3.0, k_val, theta + math.radians(60.0))
        a2 = _solve_placidus_ra(theta + math.radians(120.0), 2.0 / 3.0, k_val, theta + math.radians(120.0))
        a3 = _solve_placidus_ra(theta + math.radians(150.0), 1.0 / 3.0, k_val, theta + math.radians(150.0))
        return _symmetric_cusps({
            10: mc,
            11: _pi_mer(a11, cos_eps),
            12: _pi_mer(a12, cos_eps),
            1: asc,
            2: _pi_mer(a2, cos_eps),
            3: _pi_mer(a3, cos_eps),
        })
    if system == "G":
        k_val = _placidus_or_gauquelin_k(geom)
        half_sectors: list[float] = []
        for m in range(1, 19):
            j = (m - 1) % 9
            q = (m - 1) // 9
            if q == 0:
                f = (9 - j) / 9.0
                base = theta + f * 0.5 * math.pi
                alpha = _solve_placidus_ra(base, f, k_val, base)
            else:
                f = j / 9.0
                base = theta - f * 0.5 * math.pi
                alpha = _solve_placidus_ra(base, -f, k_val, base)
            half_sectors.append(_pi_mer(alpha, cos_eps))
        return tuple(half_sectors + [_norm360(s + 180.0) for s in half_sectors])
    if system in ("I", "i"):
        if abs(cos_phi) < 1e-15:
            raise PolarHousesError("Sunshine houses undefined at exact geographic pole")
        tan_phi = sin_phi / cos_phi
        sun_dec = _sun_declination_rad(tt, precession, nutation, eph)
        v = tan_phi * math.tan(sun_dec)
        if abs(v) >= 1.0:
            raise PolarHousesError(
                f"Sunshine houses undefined when Sun is circumpolar (|tan(phi)*tan(dec_Sun)|={abs(v):.6f} >= 1)"
            )
        ad_sun = math.asin(v)
        dsa = 0.5 * math.pi + ad_sun
        nsa = 0.5 * math.pi - ad_sun
        h_offsets = (
            dsa,
            dsa + nsa / 3.0,
            dsa + 2.0 * nsa / 3.0,
            math.pi,
            math.pi + nsa / 3.0,
            math.pi + 2.0 * nsa / 3.0,
            -dsa,
            -2.0 * dsa / 3.0,
            -dsa / 3.0,
            0.0,
            dsa / 3.0,
            2.0 * dsa / 3.0,
        )
        return tuple(
            _master_cusp(
                theta, sin_phi, cos_phi, sin_eps, cos_eps, math.atan2(math.sin(hk), math.cos(hk) + v)
            )
            for hk in h_offsets
        )
    if system == "Y":
        # Pole-safe APC formulation: tan(d_asc)*tan(phi) == sin(kv) identically.
        tan_eps = sin_eps / cos_eps
        denom = cos_phi + sin_phi * tan_eps * sin_t
        if abs(denom) < 1e-15:
            kv = math.copysign(0.5 * math.pi, sin_phi * tan_eps * cos_t)
        else:
            kv = math.atan((sin_phi * tan_eps * cos_t) / denom)
        sin_kv = math.sin(kv)
        shift_180 = 180.0 if s_east < 0.0 else 0.0
        cusps = []
        for n in range(1, 13):
            if n <= 7:
                an = kv + theta + 0.5 * math.pi + (n - 1) * (0.5 * math.pi - kv) / 3.0
            else:
                an = kv + theta + 0.5 * math.pi + (n - 13) * (0.5 * math.pi + kv) / 3.0
            yn = cos_phi * (sin_kv * sin_t + math.sin(an))
            xn = cos_phi * cos_eps * (sin_kv * cos_t + math.cos(an)) + sin_eps * sin_phi * math.sin(theta - an)
            cusps.append(_norm360(math.degrees(math.atan2(yn, xn)) + shift_180))
        return tuple(cusps)
    raise ValueError(f"unknown house system {system!r}")


def houses(
    tt: float,
    ut1: float,
    lat_deg: float,
    lon_deg: float,
    system: str = "P",
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    ayanamsa: str | float | int | None = None,
    eph=None,
    polar_fallback: str | None = None,
) -> HousesResult:
    """Compute house cusps and primary angles for any of the 26 house systems."""
    if system not in HOUSE_SYSTEMS:
        raise ValueError(f"unknown house system {system!r}; expected one of {tuple(HOUSE_SYSTEMS)}")
    if polar_fallback is not None and polar_fallback not in HOUSE_SYSTEMS:
        raise ValueError(
            f"unknown polar_fallback system {polar_fallback!r}; expected one of {tuple(HOUSE_SYSTEMS)}"
        )

    tt_f, ut1_f, lat_f, lon_f = _validate_inputs(tt, ut1, lat_deg, lon_deg)
    ayan_deg = _resolve_ayanamsa_offset(ayanamsa, tt_f, precession, nutation, eph)
    geom = _compute_geometry(tt_f, ut1_f, lat_f, lon_f, precession, nutation)

    used_system = system
    try:
        cusps_trop = _compute_tropical_cusps(used_system, geom, tt_f, precession, nutation, eph)
    except PolarHousesError:
        if polar_fallback is None:
            raise
        used_system = polar_fallback
        cusps_trop = _compute_tropical_cusps(used_system, geom, tt_f, precession, nutation, eph)

    shift = 0.0 if ayan_deg is None else ayan_deg
    asc = _norm360(geom["asc"] - shift)
    mc = _norm360(geom["mc"] - shift)
    dsc = _norm360(geom["dsc"] - shift)
    ic = _norm360(geom["ic"] - shift)
    vertex = _norm360(geom["vertex"] - shift)
    east_point = _norm360(geom["east_point"] - shift)

    if ayan_deg is None:
        cusps = cusps_trop
    elif used_system == "N":
        cusps = cusps_trop
    elif used_system == "W":
        c1 = 30.0 * math.floor(asc / 30.0)
        cusps = tuple(_norm360(c1 + 30.0 * k) for k in range(12))
    else:
        cusps = tuple(_norm360(c - shift) for c in cusps_trop)

    if used_system in ("C", "J", "R", "T", "Y") and abs((cusps[9] - mc + 180.0) % 360.0 - 180.0) > 90.0:
        mc = cusps[9]
        ic = (mc + 180.0) % 360.0

    return HousesResult(
        cusps=cusps,
        asc=asc,
        mc=mc,
        armc=geom["armc"],
        vertex=vertex,
        east_point=east_point,
        dsc=dsc,
        ic=ic,
        system=used_system,
    )


def _signed_step(a_deg: float, b_deg: float) -> float:
    return ((b_deg - a_deg + 180.0) % 360.0) - 180.0


def houses_reversed(cusps: tuple[float, ...] | list[float]) -> bool:
    """Return ``True`` when cusps wind clockwise (decreasing longitude), as in polar charts or Gauquelin."""
    n = len(cusps)
    if n < 2:
        raise ValueError(f"cusps must contain at least 2 elements, got {n}")
    c = [float(x) % 360.0 for x in cusps]
    fwd_sum = sum((c[(i + 1) % n] - c[i]) % 360.0 for i in range(n))
    bwd_sum = sum((c[i] - c[(i + 1) % n]) % 360.0 for i in range(n))
    if abs(fwd_sum - 360.0) < _WINDING_TOL_DEG:
        return False
    if abs(bwd_sum - 360.0) < _WINDING_TOL_DEG:
        return True
    winding = sum(_signed_step(c[i], c[(i + 1) % n]) for i in range(n))
    return winding < -_WINDING_TOL_DEG


def house_index(lon_deg: float, cusps: tuple[float, ...] | list[float]) -> int:
    """Return 1-based house/sector index (``1..N``) for ``lon_deg`` with direction-aware winding."""
    n = len(cusps)
    if n < 2:
        raise ValueError(f"cusps must contain at least 2 elements, got {n}")
    lam = float(lon_deg) % 360.0
    if not math.isfinite(lam):
        raise ValueError("lon_deg must be finite")
    c = [float(x) % 360.0 for x in cusps]

    # 1. Exact cusp boundary match (prefer first non-zero-width house if collapsed cusps coincide).
    matches = [
        i
        for i in range(n)
        if min((lam - c[i]) % 360.0, (c[i] - lam) % 360.0) < _CUSP_MATCH_TOL_DEG
    ]
    if matches:
        for i in matches:
            j = (i + 1) % n
            if min((c[j] - c[i]) % 360.0, (c[i] - c[j]) % 360.0) > _CUSP_MATCH_TOL_DEG:
                return i + 1
        return matches[0] + 1

    # 2. Check strict forward or backward monotonicity first (handles >180 deg single houses).
    fwd_spans = [(c[(i + 1) % n] - c[i]) % 360.0 for i in range(n)]
    bwd_spans = [(c[i] - c[(i + 1) % n]) % 360.0 for i in range(n)]

    if abs(sum(fwd_spans) - 360.0) < _WINDING_TOL_DEG:
        for i, span in enumerate(fwd_spans):
            if 0.0 <= (lam - c[i]) % 360.0 < span:
                return i + 1

    if abs(sum(bwd_spans) - 360.0) < _WINDING_TOL_DEG:
        for i, span in enumerate(bwd_spans):
            if 0.0 <= (c[i] - lam) % 360.0 < span:
                return i + 1

    # 3. Non-monotonic cusps: evaluate each house along its shorter circular arc and pick minimum span.
    best_index: int | None = None
    best_span = 360.0 + 1.0
    for i in range(n):
        a = c[i]
        b = c[(i + 1) % n]
        fwd = (b - a) % 360.0
        if fwd == 0.0:
            continue
        if fwd <= 180.0:
            inside = 0.0 <= (lam - a) % 360.0 < fwd
            span = fwd
        else:
            bwd = 360.0 - fwd
            inside = 0.0 <= (a - lam) % 360.0 < bwd
            span = bwd
        if inside and span < best_span:
            best_index = i
            best_span = span
    if best_index is not None:
        return best_index + 1

    # 4. Nearest-cusp fallback.
    best_i = min(range(n), key=lambda i: min((lam - c[i]) % 360.0, (c[i] - lam) % 360.0))
    return best_i + 1
