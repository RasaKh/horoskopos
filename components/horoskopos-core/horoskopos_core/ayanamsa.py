# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Published sidereal ayanamsa definitions (IAU 2006 / Vondrak precession & star-anchored)."""
from __future__ import annotations

import erfa
import numpy as np

from . import apparent as _apparent
from . import stars as _stars

AYANAMSA_NAMES: tuple[str, ...] = (
    "LAHIRI",
    "TRUE_CITRA",
    "FAGAN_BRADLEY",
    "RAMAN",
    "KRISHNAMURTI",
    "YUKTESHWAR",
    "DELUCE",
    "DJWHAL_KHUL",
    "JN_BHASIN",
    "USHASHASHI",
    "SASSANIAN",
    "GALCENT_0SAG",
    "TRUE_REVATI",
    "TRUE_PUSHYA",
    "ALDEBARAN_15TAU",
    "J2000",
    "B1950",
    "J1900",
    "BABYL_KUGLER1",
    "BABYL_KUGLER2",
    "BABYL_KUGLER3",
    "BABYL_HUBER",
    "HIPPARCHOS",
)


def _dms(deg: float, arcmin: float = 0.0, arcsec: float = 0.0) -> float:
    sign = -1.0 if deg < 0 or arcmin < 0 or arcsec < 0 else 1.0
    return sign * (abs(deg) + abs(arcmin) / 60.0 + abs(arcsec) / 3600.0)


# Precession-based ayanamsas: canonical name -> (defining_epoch_jd_tt, initial_offset_deg).
_EPOCH_AYANAMSAS: dict[str, tuple[float, float]] = {
    "LAHIRI": (2435553.5, _dms(23, 15, 0.658)),               # 1956-03-21 00:00 TT (true equinox, IAE 1985+)
    "FAGAN_BRADLEY": (2433282.42345905, _dms(24, 2, 31.36)),   # B1950.0, SVP 5d57'28.64" Pisces
    "RAMAN": (2415020.0, _dms(21, 0, 51.0)),                   # J1900.0 ((1900 - 397) * 50 1/3", B.V. Raman)
    "KRISHNAMURTI": (2415099.5, _dms(22, 22, 0.0)),            # 1900-03-21 00:00 TT (KP Reader I, vernal equinox 1900)
    "YUKTESHWAR": (2415020.0, _dms(21, 4, 56.0)),              # J1900.0 (21d04'56", Sri Yukteswar)
    "DELUCE": (1721057.5, 0.0),                                # 0000-01-01 00:00 Julian (1 BCE Jan 1, DeLuce)
    "DJWHAL_KHUL": (2494424.0, 30.0),                          # 2117-05-26 12:00 TT (30 deg, Age of Aquarius 2117)
    "JN_BHASIN": (1854238.5, 0.0),                             # 364-08-19
    "USHASHASHI": (1925433.5, 0.0),                            # 559-07-23
    "SASSANIAN": (1927135.8812, 0.0),                          # 564-03-20 (Zij al-Shah)
    "J2000": (2451545.0, 0.0),                                 # J2000.0 mean equinox
    "B1950": (2433282.42345905, 0.0),                          # B1950.0 mean equinox
    "J1900": (2415020.0, 0.0),                                 # J1900.0 mean equinox
    "BABYL_KUGLER1": (1684532.5, -_dms(5, 40, 0.0)),           # -100-01-01 00:00 Julian, System A
    "BABYL_KUGLER2": (1684532.5, -_dms(4, 16, 0.0)),           # -100-01-01 00:00 Julian, System B
    "BABYL_KUGLER3": (1684532.5, -_dms(3, 25, 0.0)),           # -100-01-01 00:00 Julian, normal-star fit
    "BABYL_HUBER": (1684532.5, -_dms(4, 28, 0.0)),             # -100-01-01 00:00 Julian, Huber (1958)
    "HIPPARCHOS": (1674484.0, -_dms(9, 20, 0.0)),              # -128-06-27 12:00 Julian (-9d20'00", Mercier)
    "ALDEBARAN_15TAU": (1684532.5, -_dms(4, 26, 28.52)),       # -100-01-01 00:00 Julian, Aldebaran at 15 Tau (45 deg)
}

# Epoch ayanamsas defined relative to the TRUE (nutated) equinox of their epoch t0.
_TRUE_EPOCH_AYANAMSAS: frozenset[str] = frozenset({"LAHIRI"})

# Star-anchored ayanamsas: canonical name -> (catalog_star_name, target_sidereal_lon_deg).
_STAR_AYANAMSAS: dict[str, tuple[str, float]] = {
    "TRUE_CITRA": ("Spica", 180.0),
    "GALCENT_0SAG": ("Galactic Center", 240.0),
    "TRUE_REVATI": ("Revati", _dms(359, 50, 0.0)),
    "TRUE_PUSHYA": ("Pushya", 106.0),
}

_ALIASES: dict[str, str] = {
    "SPICA": "TRUE_CITRA",
    "TRUE_CHITRA": "TRUE_CITRA",
    "CHITRA": "TRUE_CITRA",
    "CITRA": "TRUE_CITRA",
    "KP": "KRISHNAMURTI",
    "FAGAN": "FAGAN_BRADLEY",
    "BRADLEY": "FAGAN_BRADLEY",
    "BHASIN": "JN_BHASIN",
    "USHA_SHASHI": "USHASHASHI",
    "REVATI": "TRUE_REVATI",
    "PUSHYA": "TRUE_PUSHYA",
    "ALDEBARAN": "ALDEBARAN_15TAU",
    "GALCENT": "GALCENT_0SAG",
    "GALACTIC_CENTER": "GALCENT_0SAG",
    "HIPPARCHUS": "HIPPARCHOS",
    "KUGLER1": "BABYL_KUGLER1",
    "KUGLER2": "BABYL_KUGLER2",
    "KUGLER3": "BABYL_KUGLER3",
    "HUBER": "BABYL_HUBER",
}


def resolve_ayanamsa_name(name: str) -> str:
    """Resolve an ayanamsa name or alias (case-insensitive) to its canonical uppercase key."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"ayanamsa name must be a non-empty string, not {name!r}")
    norm = "_".join(name.strip().upper().replace("-", "_").split())
    canon = _ALIASES.get(norm, norm)
    if canon not in _EPOCH_AYANAMSAS and canon not in _STAR_AYANAMSAS:
        raise ValueError(f"unknown ayanamsa {name!r}; expected one of {AYANAMSA_NAMES}")
    return canon


def _signed_deg(deg: np.ndarray) -> np.ndarray:
    """Normalize angles to [-180, 180) degrees."""
    return ((deg + 180.0) % 360.0) - 180.0


def _nutation_angles(tt_arr: np.ndarray, nutation: str) -> tuple[np.ndarray, np.ndarray]:
    d1, d2 = _apparent.DJM0, tt_arr - _apparent.DJM0
    if nutation == "2000a":
        return erfa.nut06a(d1, d2)
    if nutation == "2000b":
        return erfa.nut00b(d1, d2)
    raise ValueError(f"nutation must be '2000a' or '2000b', not {nutation!r}")


def ayanamsa_deg(
    name: str,
    tt,
    *,
    eph=None,
    precession: str = "vondrak",
    nutation: str = "2000a",
    deflection: bool = True,
    aberration: bool = True,
    mean: bool = False,
    _anchors=None,
) -> float | np.ndarray:
    """Return ayanamsa offset in degrees at TT Julian date(s).

    By default (``mean=False``), returns the true-equinox ayanamsa so that
    subtracting it from tropical true-equinox longitude yields nutation-free
    sidereal longitude (``lambda_sidereal = (lambda_tropical - ayanamsa) % 360.0``).
    When ``mean=True``, returns the mean-equinox ayanamsa without nutation ``dpsi``.
    """
    canon = resolve_ayanamsa_name(name)
    scalar = np.ndim(tt) == 0
    tt_arr = np.atleast_1d(np.asarray(tt, float))
    if tt_arr.ndim != 1:
        raise ValueError("tt must be a scalar or 1D array")

    if canon in _STAR_AYANAMSAS:
        if eph is None:
            raise ValueError(f"ayanamsa {canon!r} is star-anchored and requires eph=Ephemeris(...)")
        star_name, target_lon = _STAR_AYANAMSAS[canon]
        pos = _stars.star_position(
            eph,
            star_name,
            tt_arr,
            precession=precession,
            nutation=nutation,
            deflection=deflection,
            aberration=aberration,
            _anchors=_anchors,
        )
        lon_deg = pos.lon
        if mean:
            dpsi, _ = _nutation_angles(tt_arr, nutation)
            lon_deg = lon_deg - np.degrees(dpsi)
        deg = _signed_deg(lon_deg - target_lon)
    else:
        t0, offset0 = _EPOCH_AYANAMSAS[canon]
        if canon in _TRUE_EPOCH_AYANAMSAS:
            R0, eps0 = _apparent.npb_matrix(t0, precession, nutation)
        else:
            R0, eps0 = _apparent.mean_npb_matrix(t0, precession)
        lam0 = np.radians(offset0)
        w0 = np.array(
            [
                np.cos(lam0),
                np.cos(eps0[0]) * np.sin(lam0),
                np.sin(eps0[0]) * np.sin(lam0),
            ],
            dtype=float,
        )
        u_gcrs = R0[0].T @ w0
        if mean:
            R, eps = _apparent.mean_npb_matrix(tt_arr, precession)
        else:
            R, eps = _apparent.npb_matrix(tt_arr, precession, nutation)
        w = np.einsum("nij,j->in", R, u_gcrs)
        ce, se = np.cos(eps), np.sin(eps)
        x = w[0]
        y = ce * w[1] + se * w[2]
        deg = _signed_deg(np.degrees(np.arctan2(y, x)))

    return float(deg[0]) if scalar else deg
