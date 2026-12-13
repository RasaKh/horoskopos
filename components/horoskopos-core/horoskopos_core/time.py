# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Time scales, calendar conversions, Delta-T, obliquity, and sidereal time."""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

import erfa
import numpy as np

from .apparent import DJM0, PRECESSION_MODELS, npb_matrix, vondrak_obliquity

J2000 = 2451545.0
_DAYS_PER_JULIAN_CENTURY = 36525.0
_SECONDS_PER_DAY = 86400.0
_GREGORIAN_CYCLE_DAYS = 146097.0   # exact days in 400 Gregorian years
_ERFA_SIDEREAL_MAX_DAYS = 2000.0 * 365.25
_NUTATION_MODELS = ("2000a", "2000b")

# Mean CIO locator offset at J2000.0 (rad): +0.000094 arcsec per IAU 2006 / ERFA gmst06.
_S0_MEAN_J2000 = 0.000094 * math.pi / (180.0 * 3600.0)
# True CIO locator offset at J2000.0 (rad), consistent with ERFA xys06a at J2000.0.
_S0_TRUE_J2000 = float(
    erfa.s06(DJM0, J2000 - DJM0, *erfa.xys06a(DJM0, J2000 - DJM0)[:2])
)

# 32-point Gauss-Legendre quadrature nodes and weights on [-1, 1] for Vondrak CIO locator.
_GL_NODES, _GL_WEIGHTS = np.polynomial.legendre.leggauss(32)

# Observed Delta-T (TT - UT1) table [seconds]:
# - 1620..1655 (5-yr): Stephenson & Morrison (1984) / Astronomical Almanac
# - 1660..1955 (5-yr): USNO historic_deltat.data (McCarthy & Babcock 1986)
# - 1960..1973 (annual Jan 1): USNO historic_deltat.data
# - 1974..2026 (annual Jan 1) + 2026-10-01: USNO deltat.data
_DELTAT_ROWS: tuple[tuple[int, int, int, float], ...] = (
    (1620, 1, 1, 124.00), (1625, 1, 1, 102.00), (1630, 1, 1, 85.00), (1635, 1, 1, 72.00),
    (1640, 1, 1, 62.00), (1645, 1, 1, 54.00), (1650, 1, 1, 48.00), (1655, 1, 1, 43.00),
    (1660, 1, 1, 38.000), (1665, 1, 1, 36.000), (1670, 1, 1, 31.000), (1675, 1, 1, 27.000),
    (1680, 1, 1, 26.000), (1685, 1, 1, 24.000), (1690, 1, 1, 22.000), (1695, 1, 1, 21.000),
    (1700, 1, 1, 21.000), (1705, 1, 1, 19.000), (1710, 1, 1, 20.000), (1715, 1, 1, 21.000),
    (1720, 1, 1, 21.100), (1725, 1, 1, 20.000), (1730, 1, 1, 16.600), (1735, 1, 1, 14.300),
    (1740, 1, 1, 13.500), (1745, 1, 1, 13.200), (1750, 1, 1, 13.700), (1755, 1, 1, 14.300),
    (1760, 1, 1, 14.800), (1765, 1, 1, 15.600), (1770, 1, 1, 15.700), (1775, 1, 1, 15.700),
    (1780, 1, 1, 15.600), (1785, 1, 1, 14.600), (1790, 1, 1, 13.300), (1795, 1, 1, 13.500),
    (1800, 1, 1, 12.600), (1805, 1, 1, 11.100), (1810, 1, 1, 11.200), (1815, 1, 1, 11.800),
    (1820, 1, 1, 11.130), (1825, 1, 1, 9.720), (1830, 1, 1, 7.950), (1835, 1, 1, 6.730),
    (1840, 1, 1, 6.220), (1845, 1, 1, 6.370), (1850, 1, 1, 6.550), (1855, 1, 1, 7.260),
    (1860, 1, 1, 7.350), (1865, 1, 1, 5.920), (1870, 1, 1, 1.040), (1875, 1, 1, -3.190),
    (1880, 1, 1, -5.360), (1885, 1, 1, -5.740), (1890, 1, 1, -5.860), (1895, 1, 1, -6.410),
    (1900, 1, 1, -2.700), (1905, 1, 1, 3.920), (1910, 1, 1, 10.380), (1915, 1, 1, 17.190),
    (1920, 1, 1, 21.410), (1925, 1, 1, 23.630), (1930, 1, 1, 24.020), (1935, 1, 1, 23.910),
    (1940, 1, 1, 24.350), (1945, 1, 1, 26.760), (1950, 1, 1, 29.150), (1955, 1, 1, 31.070),
    (1960, 1, 1, 33.1500), (1961, 1, 1, 33.5840), (1962, 1, 1, 33.9920), (1963, 1, 1, 34.4660),
    (1964, 1, 1, 35.0300), (1965, 1, 1, 35.7380), (1966, 1, 1, 36.5460), (1967, 1, 1, 37.4290),
    (1968, 1, 1, 38.2910), (1969, 1, 1, 39.2040), (1970, 1, 1, 40.1820), (1971, 1, 1, 41.1700),
    (1972, 1, 1, 42.2270), (1973, 1, 1, 43.3730), (1974, 1, 1, 44.4841), (1975, 1, 1, 45.4761),
    (1976, 1, 1, 46.4567), (1977, 1, 1, 47.5214), (1978, 1, 1, 48.5344), (1979, 1, 1, 49.5861),
    (1980, 1, 1, 50.5387), (1981, 1, 1, 51.3808), (1982, 1, 1, 52.1668), (1983, 1, 1, 52.9565),
    (1984, 1, 1, 53.7882), (1985, 1, 1, 54.3427), (1986, 1, 1, 54.8713), (1987, 1, 1, 55.3222),
    (1988, 1, 1, 55.8197), (1989, 1, 1, 56.3000), (1990, 1, 1, 56.8553), (1991, 1, 1, 57.5653),
    (1992, 1, 1, 58.3092), (1993, 1, 1, 59.1218), (1994, 1, 1, 59.9845), (1995, 1, 1, 60.7853),
    (1996, 1, 1, 61.6287), (1997, 1, 1, 62.2950), (1998, 1, 1, 62.9659), (1999, 1, 1, 63.4673),
    (2000, 1, 1, 63.8285), (2001, 1, 1, 64.0908), (2002, 1, 1, 64.2998), (2003, 1, 1, 64.4734),
    (2004, 1, 1, 64.5736), (2005, 1, 1, 64.6876), (2006, 1, 1, 64.8452), (2007, 1, 1, 65.1464),
    (2008, 1, 1, 65.4573), (2009, 1, 1, 65.7768), (2010, 1, 1, 66.0699), (2011, 1, 1, 66.3246),
    (2012, 1, 1, 66.6030), (2013, 1, 1, 66.9069), (2014, 1, 1, 67.2810), (2015, 1, 1, 67.6439),
    (2016, 1, 1, 68.1024), (2017, 1, 1, 68.5927), (2018, 1, 1, 68.9676), (2019, 1, 1, 69.2202),
    (2020, 1, 1, 69.3612), (2021, 1, 1, 69.3594), (2022, 1, 1, 69.2945), (2023, 1, 1, 69.2039),
    (2024, 1, 1, 69.1752), (2025, 1, 1, 69.1377), (2026, 1, 1, 69.1099), (2026, 10, 1, 69.2065),
)


def _days_in_month(year: int, month: int, gregorian: bool) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    if gregorian:
        leap = (year % 4 == 0) and (year % 100 != 0 or year % 400 == 0)
    else:
        leap = year % 4 == 0
    return 29 if leap else 28


def _validate_ymd(year: int, month: int, day: int, gregorian: bool) -> tuple[int, int, int]:
    yi, mi, di = int(year), int(month), int(day)
    if yi != year or mi != month or di != day:
        raise ValueError("year, month, and day must be integers")
    if not (1 <= mi <= 12):
        raise ValueError(f"month must be in 1..12, got {mi}")
    max_d = _days_in_month(yi, mi, gregorian)
    if not (1 <= di <= max_d):
        raise ValueError(f"day {di} out of range for {yi:04d}-{mi:02d} (1..{max_d})")
    return yi, mi, di


def julday(
    year: int,
    month: int,
    day: int,
    hour: float = 0.0,
    *,
    gregorian: bool = True,
) -> float:
    """Convert calendar date and UT hour to Julian Date.

    Uses astronomical year numbering (year 0 = 1 BCE, year -1 = 2 BCE).
    For Gregorian dates, uses ``erfa.cal2jd`` (with 400-year exact cycle
    shifting below -4799). For Julian calendar dates, uses the exact
    Meeus / Fliegel-Van Flandern formula.
    """
    yi, mi, di = _validate_ymd(year, month, day, gregorian)
    hr = float(hour)
    if not math.isfinite(hr):
        raise ValueError("hour must be finite")

    if gregorian:
        shift_cycles = 0
        if yi < -4799:
            shift_cycles = (-4799 - yi + 399) // 400
            yi += shift_cycles * 400
        djm0, djm = erfa.cal2jd(yi, mi, di)
        return float(djm0 + djm) - shift_cycles * _GREGORIAN_CYCLE_DAYS + hr / 24.0

    if mi <= 2:
        yi -= 1
        mi += 12
    return (
        math.floor(365.25 * (yi + 4716))
        + math.floor(30.6001 * (mi + 1))
        + di
        - 1524.5
        + hr / 24.0
    )


def revjul(jd: float, *, gregorian: bool = True) -> tuple[int, int, int, float]:
    """Convert Julian Date to ``(year, month, day, hour)``.

    Uses ``erfa.jd2cal`` for Gregorian dates (with 400-year exact cycle
    shifting below JD -68569.5) and the exact Meeus inverse for Julian dates.
    """
    jd_f = float(jd)
    if not math.isfinite(jd_f):
        raise ValueError("jd must be finite")

    if gregorian:
        shift_cycles = 0
        if jd_f < -68569.5:
            shift_cycles = int(math.ceil((-68569.5 - jd_f) / _GREGORIAN_CYCLE_DAYS))
            jd_f += shift_cycles * _GREGORIAN_CYCLE_DAYS
        yi, mi, di, fd = erfa.jd2cal(DJM0, jd_f - DJM0)
        return int(yi) - shift_cycles * 400, int(mi), int(di), float(fd * 24.0)

    jd_plus = jd_f + 0.5
    z = math.floor(jd_plus)
    f = jd_plus - z
    b = z + 1524
    c = math.floor((b - 122.1) / 365.25)
    d = math.floor(365.25 * c)
    e = math.floor((b - d) / 30.6001)
    day = int(b - d - math.floor(30.6001 * e))
    month = int(e - 1 if e < 14 else e - 13)
    year = int(c - 4716 if month > 2 else c - 4715)
    return year, month, day, f * 24.0


def _pchip_slopes(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Fritsch-Carlson monotonic piecewise cubic Hermite slopes."""
    h = np.diff(x)
    delta = np.diff(y) / h
    d = np.zeros_like(y)
    same_sign = (delta[:-1] * delta[1:]) > 0.0
    w1 = 2.0 * h[1:] + h[:-1]
    w2 = h[1:] + 2.0 * h[:-1]
    idx = np.where(same_sign)[0]
    d[idx + 1] = (w1[idx] + w2[idx]) / (w1[idx] / delta[idx] + w2[idx] / delta[idx + 1])

    # One-sided shape-preserving endpoint slopes.
    d0 = ((2.0 * h[0] + h[1]) * delta[0] - h[0] * delta[1]) / (h[0] + h[1])
    if d0 * delta[0] <= 0.0:
        d0 = 0.0
    elif (delta[0] * delta[1] <= 0.0) and (abs(d0) > 3.0 * abs(delta[0])):
        d0 = 3.0 * delta[0]
    d[0] = d0

    dn = ((2.0 * h[-1] + h[-2]) * delta[-1] - h[-1] * delta[-2]) / (h[-1] + h[-2])
    if dn * delta[-1] <= 0.0:
        dn = 0.0
    elif (delta[-1] * delta[-2] <= 0.0) and (abs(dn) > 3.0 * abs(delta[-1])):
        dn = 3.0 * delta[-1]
    d[-1] = dn
    return d


_DT_KNOTS_JD = np.array(
    [sum(erfa.cal2jd(y, m, d)) for y, m, d, _ in _DELTAT_ROWS], dtype=float
)
_DT_KNOTS_VAL = np.array([v for _, _, _, v in _DELTAT_ROWS], dtype=float)
_DT_KNOTS_SLOPE = _pchip_slopes(_DT_KNOTS_JD, _DT_KNOTS_VAL)
_JD_1600 = float(sum(erfa.cal2jd(1600, 1, 1)))
_JD_2050 = float(sum(erfa.cal2jd(2050, 1, 1)))


def _eval_pchip(x: np.ndarray) -> np.ndarray:
    idx = np.clip(np.searchsorted(_DT_KNOTS_JD, x, side="right") - 1, 0, len(_DT_KNOTS_JD) - 2)
    x0 = _DT_KNOTS_JD[idx]
    x1 = _DT_KNOTS_JD[idx + 1]
    h = x1 - x0
    s = (x - x0) / h
    s2 = s * s
    s3 = s2 * s
    h00 = 2.0 * s3 - 3.0 * s2 + 1.0
    h10 = s3 - 2.0 * s2 + s
    h01 = -2.0 * s3 + 3.0 * s2
    h11 = s3 - s2
    return (
        h00 * _DT_KNOTS_VAL[idx]
        + h10 * h * _DT_KNOTS_SLOPE[idx]
        + h01 * _DT_KNOTS_VAL[idx + 1]
        + h11 * h * _DT_KNOTS_SLOPE[idx + 1]
    )


def _hermite_blend(
    x: np.ndarray,
    x0: float,
    y0: float,
    dy0_dx: float,
    x1: float,
    y1: float,
    dy1_dx: float,
) -> np.ndarray:
    h = x1 - x0
    s = (x - x0) / h
    s2 = s * s
    s3 = s2 * s
    return (
        (2.0 * s3 - 3.0 * s2 + 1.0) * y0
        + (s3 - 2.0 * s2 + s) * h * dy0_dx
        + (-2.0 * s3 + 3.0 * s2) * y1
        + (s3 - s2) * h * dy1_dx
    )


def _espenak_meeus_pre1600_and_post2050(y: np.ndarray) -> np.ndarray:
    """Vectorized Espenak & Meeus (2006) polynomials outside 1600..2050."""
    out = np.empty_like(y, dtype=float)

    m1 = y < -500.0
    if m1.any():
        u = (y[m1] - 1820.0) / 100.0
        out[m1] = -20.0 + 32.0 * u * u

    m2 = (y >= -500.0) & (y < 500.0)
    if m2.any():
        u = y[m2] / 100.0
        out[m2] = (
            10583.6
            + u * (-1014.41 + u * (33.78311 + u * (-5.952053 + u * (-0.1798452 + u * (0.022174192 + 0.0090316521 * u)))))
        )

    m3 = (y >= 500.0) & (y < 1600.0)
    if m3.any():
        u = (y[m3] - 1000.0) / 100.0
        out[m3] = (
            1574.2
            + u * (-556.01 + u * (71.23472 + u * (0.319781 + u * (-0.8503463 + u * (-0.005050998 + 0.0083572073 * u)))))
        )

    m4 = (y >= 2050.0) & (y <= 2150.0)
    if m4.any():
        ym = y[m4]
        u = (ym - 1820.0) / 100.0
        out[m4] = -20.0 + 32.0 * u * u - 0.5628 * (2150.0 - ym)

    m5 = y > 2150.0
    if m5.any():
        u = (y[m5] - 1820.0) / 100.0
        out[m5] = -20.0 + 32.0 * u * u

    return out


# Precompute boundary values/slopes (s/day) for smooth C1 transitions at 1600..1620 and 2026-10-01..2050.
_EM_1600_VAL = float(_espenak_meeus_pre1600_and_post2050(np.array([1600.0 - 1e-12]))[0])
_EM_1600_SLOPE = (
    -556.01 + 6.0 * (2.0 * 71.23472 + 6.0 * (3.0 * 0.319781 + 6.0 * (-4.0 * 0.8503463 + 6.0 * (-5.0 * 0.005050998 + 6.0 * 6.0 * 0.0083572073))))
) / (100.0 * 365.2425)
_EM_2050_VAL = -20.0 + 32.0 * ((2050.0 - 1820.0) / 100.0) ** 2 - 0.5628 * 100.0
_EM_2050_SLOPE = (64.0 * ((2050.0 - 1820.0) / 100.0) / 100.0 + 0.5628) / 365.2425


def delta_t(jd_ut: float | np.ndarray) -> float | np.ndarray:
    """Return ``Delta-T = TT - UT1`` in seconds at UT1 Julian Date(s).

    Uses smooth monotonic cubic Hermite interpolation on the IERS/USNO
    observed table (1620 to 2026-10-01), Espenak & Meeus (2006) polynomials
    outside 1600..2050, and smooth C1 Hermite bridges across 1600..1620 and
    2026-10-01..2050.
    """
    scalar = np.ndim(jd_ut) == 0
    jd = np.atleast_1d(np.asarray(jd_ut, dtype=float))
    if jd.ndim != 1:
        raise ValueError("jd_ut must be a scalar or 1D array")
    if not np.isfinite(jd).all():
        raise ValueError("jd_ut must be finite")

    out = np.empty_like(jd)
    jd_lo, jd_hi = _DT_KNOTS_JD[0], _DT_KNOTS_JD[-1]

    m_tab = (jd >= jd_lo) & (jd <= jd_hi)
    if m_tab.any():
        out[m_tab] = _eval_pchip(jd[m_tab])

    m_pre_bridge = (jd >= _JD_1600) & (jd < jd_lo)
    if m_pre_bridge.any():
        out[m_pre_bridge] = _hermite_blend(
            jd[m_pre_bridge],
            _JD_1600,
            _EM_1600_VAL,
            _EM_1600_SLOPE,
            jd_lo,
            float(_DT_KNOTS_VAL[0]),
            float(_DT_KNOTS_SLOPE[0]),
        )

    m_post_bridge = (jd > jd_hi) & (jd < _JD_2050)
    if m_post_bridge.any():
        out[m_post_bridge] = _hermite_blend(
            jd[m_post_bridge],
            jd_hi,
            float(_DT_KNOTS_VAL[-1]),
            float(_DT_KNOTS_SLOPE[-1]),
            _JD_2050,
            _EM_2050_VAL,
            _EM_2050_SLOPE,
        )

    m_far = (jd < _JD_1600) | (jd >= _JD_2050)
    if m_far.any():
        y = 2000.0 + (jd[m_far] - 2451544.5) / 365.2425
        out[m_far] = _espenak_meeus_pre1600_and_post2050(y)

    return float(out[0]) if scalar else out


def ut_to_tt(jd_ut: float | np.ndarray) -> float | np.ndarray:
    """Convert UT1 Julian Date(s) to TT Julian Date(s)."""
    scalar = np.ndim(jd_ut) == 0
    jd = np.atleast_1d(np.asarray(jd_ut, dtype=float))
    if jd.ndim != 1:
        raise ValueError("jd_ut must be a scalar or 1D array")
    tt = jd + np.asarray(delta_t(jd), dtype=float) / _SECONDS_PER_DAY
    return float(tt[0]) if scalar else tt


def tt_to_ut(jd_tt: float | np.ndarray) -> float | np.ndarray:
    """Convert TT Julian Date(s) to UT1 Julian Date(s) via 2-iteration Newton inverse."""
    scalar = np.ndim(jd_tt) == 0
    tt = np.atleast_1d(np.asarray(jd_tt, dtype=float))
    if tt.ndim != 1:
        raise ValueError("jd_tt must be a scalar or 1D array")
    if not np.isfinite(tt).all():
        raise ValueError("jd_tt must be finite")

    u = tt - np.asarray(delta_t(tt), dtype=float) / _SECONDS_PER_DAY
    for _ in range(2):
        dt_s = np.asarray(delta_t(u), dtype=float)
        res = u + dt_s / _SECONDS_PER_DAY - tt
        dt_plus = np.asarray(delta_t(u + 0.5), dtype=float)
        dt_minus = np.asarray(delta_t(u - 0.5), dtype=float)
        slope = 1.0 + (dt_plus - dt_minus) / _SECONDS_PER_DAY
        u = u - res / slope
    return float(u[0]) if scalar else u


def datetime_to_jd_ut(dt_obj: datetime) -> float:
    """Convert a Python ``datetime`` (aware -> UTC, naive -> UT) to JD UT."""
    if not isinstance(dt_obj, datetime):
        raise TypeError("dt_obj must be a datetime instance")
    if dt_obj.tzinfo is not None:
        dt_obj = dt_obj.astimezone(timezone.utc)
    hour = (
        dt_obj.hour
        + dt_obj.minute / 60.0
        + (dt_obj.second + dt_obj.microsecond * 1e-6) / 3600.0
    )
    return julday(dt_obj.year, dt_obj.month, dt_obj.day, hour, gregorian=True)


def jd_ut_to_datetime(jd_ut: float) -> datetime:
    """Convert JD UT to a timezone-aware UTC ``datetime``."""
    year, month, day, hour = revjul(jd_ut, gregorian=True)
    if not (1 <= year <= 9999):
        raise ValueError(f"year {year} outside Python datetime range 1..9999")
    total_us = round(hour * 3_600_000_000)
    return datetime(year, month, day, tzinfo=timezone.utc) + timedelta(microseconds=total_us)


def obliquity_rad(
    tt: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
    true: bool = True,
) -> float | np.ndarray:
    """Mean or true obliquity of the ecliptic (radians), consistent with ``apparent.npb_matrix``."""
    scalar = np.ndim(tt) == 0
    tt_arr = np.atleast_1d(np.asarray(tt, dtype=float))
    if tt_arr.ndim != 1:
        raise ValueError("tt must be a scalar or 1D array")
    if not np.isfinite(tt_arr).all():
        raise ValueError("tt must be finite")

    d1, d2 = DJM0, tt_arr - DJM0
    if precession == "vondrak":
        epsa = vondrak_obliquity(tt_arr)
    elif precession in ("swiss", "iau2006"):
        epsa = erfa.obl06(d1, d2)
    else:
        raise ValueError(f"precession must be one of {PRECESSION_MODELS}, not {precession!r}")

    if true:
        if nutation == "2000a":
            _, deps = erfa.nut06a(d1, d2)
        elif nutation == "2000b":
            _, deps = erfa.nut00b(d1, d2)
        else:
            raise ValueError(f"nutation must be one of {_NUTATION_MODELS}, not {nutation!r}")
        eps = epsa + deps
    else:
        eps = epsa

    return float(eps[0]) if scalar else eps


def _vondrak_mean_cio_integral(tt_arr: np.ndarray) -> np.ndarray:
    """32-pt Gauss-Legendre integral of (Y*dX - X*dY)/(1+Z) for Vondrak 2011 mean CIP."""
    half = 0.5 * (tt_arr - J2000)
    mid = 0.5 * (tt_arr + J2000)
    # Shape (N, 32)
    tau = half[:, None] * _GL_NODES[None, :] + mid[:, None]
    tau_flat = tau.ravel()
    h = 1.0  # days; smooth 26,000-yr precession pole

    rm = erfa.ltpb(erfa.epj(DJM0, tau_flat - DJM0))
    rp = erfa.ltpb(erfa.epj(DJM0, (tau_flat + h) - DJM0))
    rn = erfa.ltpb(erfa.epj(DJM0, (tau_flat - h) - DJM0))

    x, y, z = rm[:, 2, 0], rm[:, 2, 1], rm[:, 2, 2]
    dx = (rp[:, 2, 0] - rn[:, 2, 0]) / (2.0 * h)
    dy = (rp[:, 2, 1] - rn[:, 2, 1]) / (2.0 * h)
    integrand = ((y * dx - x * dy) / (1.0 + z)).reshape(tt_arr.size, 32)
    return half * (integrand @ _GL_WEIGHTS)


def _vondrak_mean_cip_and_s(tt_arr: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    rm = erfa.ltpb(erfa.epj(DJM0, tt_arr - DJM0))
    s_mean = _S0_MEAN_J2000 + _vondrak_mean_cio_integral(tt_arr)
    return rm, s_mean


def gmst_rad(tt: float | np.ndarray, ut1: float | np.ndarray) -> float | np.ndarray:
    """Greenwich Mean Sidereal Time (radians in ``[0, 2*pi)``).

    Uses ERFA ``gmst06`` within +/-2000 years of J2000.0 and Vondrak 2011
    long-term precession with 32-pt Gauss-Legendre CIO locator beyond +/-2000 years.
    """
    scalar = np.ndim(tt) == 0 and np.ndim(ut1) == 0
    tt_arr, ut1_arr = np.broadcast_arrays(np.asarray(tt, dtype=float), np.asarray(ut1, dtype=float))
    tt_arr = np.atleast_1d(tt_arr)
    ut1_arr = np.atleast_1d(ut1_arr)
    if tt_arr.ndim != 1:
        raise ValueError("tt and ut1 must be scalars or 1D arrays")
    if not (np.isfinite(tt_arr).all() and np.isfinite(ut1_arr).all()):
        raise ValueError("tt and ut1 must be finite")

    out = np.empty_like(tt_arr)
    near = np.abs(tt_arr - J2000) <= _ERFA_SIDEREAL_MAX_DAYS
    if near.any():
        out[near] = erfa.gmst06(DJM0, ut1_arr[near] - DJM0, DJM0, tt_arr[near] - DJM0)

    far = ~near
    if far.any():
        rm, s_mean = _vondrak_mean_cip_and_s(tt_arr[far])
        era = erfa.era00(DJM0, ut1_arr[far] - DJM0)
        eo = erfa.eors(rm, s_mean)
        out[far] = np.mod(era - eo, 2.0 * np.pi)

    return float(out[0]) if scalar else out


def gast_rad(
    tt: float | np.ndarray,
    ut1: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float | np.ndarray:
    """Greenwich Apparent Sidereal Time (radians in ``[0, 2*pi)``).

    Uses ERFA ``gst06`` with ``apparent.npb_matrix`` within +/-2000 years of
    J2000.0, and ``era00 - eors`` with the 32-pt Gauss-Legendre Vondrak CIO
    locator beyond +/-2000 years.
    """
    scalar = np.ndim(tt) == 0 and np.ndim(ut1) == 0
    tt_arr, ut1_arr = np.broadcast_arrays(np.asarray(tt, dtype=float), np.asarray(ut1, dtype=float))
    tt_arr = np.atleast_1d(tt_arr)
    ut1_arr = np.atleast_1d(ut1_arr)
    if tt_arr.ndim != 1:
        raise ValueError("tt and ut1 must be scalars or 1D arrays")
    if not (np.isfinite(tt_arr).all() and np.isfinite(ut1_arr).all()):
        raise ValueError("tt and ut1 must be finite")

    r_npb, _ = npb_matrix(tt_arr, precession=precession, nutation=nutation)
    out = np.empty_like(tt_arr)
    near = np.abs(tt_arr - J2000) <= _ERFA_SIDEREAL_MAX_DAYS
    if near.any():
        out[near] = erfa.gst06(
            DJM0, ut1_arr[near] - DJM0, DJM0, tt_arr[near] - DJM0, r_npb[near]
        )

    far = ~near
    if far.any():
        tt_far = tt_arr[far]
        rm = erfa.ltpb(erfa.epj(DJM0, tt_far - DJM0))
        integral = _vondrak_mean_cio_integral(tt_far)
        xm, ym, zm = rm[:, 2, 0], rm[:, 2, 1], rm[:, 2, 2]
        xt, yt = r_npb[far, 2, 0], r_npb[far, 2, 1]
        s_true = _S0_TRUE_J2000 + integral + (ym * (xt - xm) - xm * (yt - ym)) / (1.0 + zm)
        era = erfa.era00(DJM0, ut1_arr[far] - DJM0)
        eo = erfa.eors(r_npb[far], s_true)
        out[far] = np.mod(era - eo, 2.0 * np.pi)

    return float(out[0]) if scalar else out


def lst_rad(
    tt: float | np.ndarray,
    ut1: float | np.ndarray,
    lon_deg: float | np.ndarray,
    *,
    precession: str = "vondrak",
    nutation: str = "2000a",
) -> float | np.ndarray:
    """Local Apparent Sidereal Time (radians in ``[0, 2*pi)``) at east longitude ``lon_deg``."""
    scalar = np.ndim(tt) == 0 and np.ndim(ut1) == 0 and np.ndim(lon_deg) == 0
    tt_arr, ut1_arr, lon_arr = np.broadcast_arrays(
        np.asarray(tt, dtype=float),
        np.asarray(ut1, dtype=float),
        np.asarray(lon_deg, dtype=float),
    )
    tt_arr = np.atleast_1d(tt_arr)
    ut1_arr = np.atleast_1d(ut1_arr)
    lon_arr = np.atleast_1d(lon_arr)
    if tt_arr.ndim != 1:
        raise ValueError("tt, ut1, and lon_deg must be scalars or 1D arrays")
    if not np.isfinite(lon_arr).all():
        raise ValueError("lon_deg must be finite")

    gast = gast_rad(tt_arr, ut1_arr, precession=precession, nutation=nutation)
    out = np.mod(gast + np.radians(lon_arr), 2.0 * np.pi)
    return float(out[0]) if scalar else out
