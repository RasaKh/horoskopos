# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Traditional time-lord systems: Zodiacal Releasing and Firdaria.

Clean-room implementation from published traditional doctrine:
- Zodiacal Releasing: Vettius Valens, *Anthologies* Book IV (360-day Egyptian years,
  minor years by sign, Loosing of the Bond on the 13th sub-period).
- Firdaria: Abu Ma'shar / Al-Biruni 75-year cycle (365.2425-day tropical years,
  Chaldean descending sub-periods, Nodes without sub-periods).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

SIGNS: tuple[str, ...] = (
    "Aries",
    "Taurus",
    "Gemini",
    "Cancer",
    "Leo",
    "Virgo",
    "Libra",
    "Scorpio",
    "Sagittarius",
    "Capricorn",
    "Aquarius",
    "Pisces",
)

MINOR_YEARS: tuple[int, ...] = (15, 8, 20, 25, 19, 20, 8, 15, 12, 27, 30, 12)

DOMICILE_RULERS: tuple[str, ...] = (
    "Mars",
    "Venus",
    "Mercury",
    "Moon",
    "Sun",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Saturn",
    "Jupiter",
)

# Egyptian 360-day year scaling per releasing level (L1..L4).
_ZR_LEVEL_DAYS: dict[int, float] = {
    1: 360.0,
    2: 30.0,
    3: 2.5,
    4: 30.0 / 144.0,
}
_ZR_CYCLE_DAYS: float = sum(MINOR_YEARS) * _ZR_LEVEL_DAYS[1]  # 211 * 360 = 75960 days
_DEFAULT_HORIZON_YEARS: float = 100.0

_SOLAR_YEAR_DAYS: float = 365.2425

_CHALDEAN_ORDER: tuple[str, ...] = (
    "Saturn",
    "Jupiter",
    "Mars",
    "Sun",
    "Venus",
    "Mercury",
    "Moon",
)

_FIRDARIA_DIURNAL: tuple[tuple[str, int], ...] = (
    ("Sun", 10),
    ("Venus", 8),
    ("Mercury", 13),
    ("Moon", 9),
    ("Saturn", 11),
    ("Jupiter", 12),
    ("Mars", 7),
    ("North Node", 3),
    ("South Node", 2),
)

_FIRDARIA_NOCTURNAL: tuple[tuple[str, int], ...] = (
    ("Moon", 9),
    ("Saturn", 11),
    ("Jupiter", 12),
    ("Mars", 7),
    ("Sun", 10),
    ("Venus", 8),
    ("Mercury", 13),
    ("North Node", 3),
    ("South Node", 2),
)

_NODES: frozenset[str] = frozenset({"North Node", "South Node"})


@dataclass(frozen=True)
class ZRPeriod:
    """Single Zodiacal Releasing period at level 1..4."""

    level: int
    sign: str
    ruler: str
    start: datetime
    end: datetime
    angle_from_lot: int
    is_angular: bool
    is_peak: bool
    is_loosing_bond: bool


@dataclass(frozen=True)
class ZRTimeline:
    """Zodiacal Releasing timeline grouped by level (1..max_level)."""

    lot_sign: str
    periods: dict[int, list[ZRPeriod]]


@dataclass(frozen=True)
class ZRSnapshot:
    """Active Zodiacal Releasing periods at a single point in time."""

    lot_sign: str
    l1: ZRPeriod | None
    l2: ZRPeriod | None
    l3: ZRPeriod | None
    l4: ZRPeriod | None


@dataclass(frozen=True)
class FirdariaPeriod:
    """Single Firdaria major (level 1) or sub-period (level 2)."""

    level: int
    ruler: str
    sub_ruler: str | None
    start: datetime
    end: datetime


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _lot_sign_index(lot_lon: float) -> int:
    return int((lot_lon % 360.0) // 30.0) % 12


def _make_zr_period(
    level: int,
    sign_idx: int,
    lot_sign_idx: int,
    start: datetime,
    end: datetime,
    is_loosing_bond: bool,
) -> ZRPeriod:
    angle = ((sign_idx - lot_sign_idx) % 12) + 1
    return ZRPeriod(
        level=level,
        sign=SIGNS[sign_idx],
        ruler=DOMICILE_RULERS[sign_idx],
        start=start,
        end=end,
        angle_from_lot=angle,
        is_angular=angle in (1, 4, 7, 10),
        is_peak=(angle == 10),
        is_loosing_bond=is_loosing_bond,
    )


def _sub_period_step(parent_sign_idx: int, step: int) -> tuple[int, bool]:
    """Return (sign_idx, is_loosing_bond) for 0-based sub-period step."""
    if step < 12:
        return (parent_sign_idx + step) % 12, False
    if step == 12:
        return (parent_sign_idx + 6) % 12, True
    return (parent_sign_idx + 6 + (step - 12)) % 12, False


def _iter_sub_periods(
    level: int,
    parent_sign_idx: int,
    parent_start: datetime,
    parent_end: datetime,
    lot_sign_idx: int,
    limit: datetime | None,
):
    scale = _ZR_LEVEL_DAYS[level]
    cur = parent_start
    step = 0
    while cur < parent_end and (limit is None or cur < limit):
        sign_idx, lb = _sub_period_step(parent_sign_idx, step)
        raw_end = cur + timedelta(days=MINOR_YEARS[sign_idx] * scale)
        end = raw_end if raw_end <= parent_end else parent_end
        yield sign_idx, _make_zr_period(level, sign_idx, lot_sign_idx, cur, end, lb)
        cur = end
        step += 1


def _expand_zr_children(
    periods_by_level: dict[int, list[ZRPeriod]],
    level: int,
    max_level: int,
    parent_sign_idx: int,
    parent_start: datetime,
    parent_end: datetime,
    lot_sign_idx: int,
    limit: datetime,
) -> None:
    for sign_idx, period in _iter_sub_periods(
        level, parent_sign_idx, parent_start, parent_end, lot_sign_idx, limit
    ):
        periods_by_level[level].append(period)
        if level < max_level:
            _expand_zr_children(
                periods_by_level,
                level + 1,
                max_level,
                sign_idx,
                period.start,
                period.end,
                lot_sign_idx,
                limit,
            )


def _validate_max_level(max_level: int) -> None:
    if not 1 <= max_level <= 4:
        raise ValueError(f"max_level must be between 1 and 4, got {max_level}")


def zodiacal_releasing(
    birth_utc: datetime,
    lot_lon: float,
    *,
    max_level: int = 3,
    end_dt: datetime | None = None,
) -> ZRTimeline:
    """Compute a Zodiacal Releasing timeline from birth up to `end_dt` (default 100 years)."""
    _validate_max_level(max_level)
    birth = _to_utc(birth_utc)
    limit = (
        _to_utc(end_dt)
        if end_dt is not None
        else birth + timedelta(days=_DEFAULT_HORIZON_YEARS * _SOLAR_YEAR_DAYS)
    )
    lot_idx = _lot_sign_index(lot_lon)
    periods: dict[int, list[ZRPeriod]] = {lvl: [] for lvl in range(1, max_level + 1)}

    cur = birth
    sign_idx = lot_idx
    l1_scale = _ZR_LEVEL_DAYS[1]
    while cur < limit:
        end = cur + timedelta(days=MINOR_YEARS[sign_idx] * l1_scale)
        p1 = _make_zr_period(1, sign_idx, lot_idx, cur, end, False)
        periods[1].append(p1)
        if max_level >= 2:
            _expand_zr_children(periods, 2, max_level, sign_idx, cur, end, lot_idx, limit)
        cur = end
        sign_idx = (sign_idx + 1) % 12

    return ZRTimeline(lot_sign=SIGNS[lot_idx], periods=periods)


def zr_at_date(
    birth_utc: datetime,
    lot_lon: float,
    when: datetime,
    *,
    max_level: int = 4,
) -> ZRSnapshot:
    """Return active Zodiacal Releasing periods (L1..max_level) at `when`."""
    _validate_max_level(max_level)
    birth = _to_utc(birth_utc)
    target = _to_utc(when)
    lot_idx = _lot_sign_index(lot_lon)
    lot_sign = SIGNS[lot_idx]

    if target < birth:
        return ZRSnapshot(lot_sign=lot_sign, l1=None, l2=None, l3=None, l4=None)

    elapsed_days = (target - birth).total_seconds() / 86400.0
    full_cycles = int(elapsed_days // _ZR_CYCLE_DAYS)
    cur = birth + timedelta(days=full_cycles * _ZR_CYCLE_DAYS)
    sign_idx = lot_idx
    l1_scale = _ZR_LEVEL_DAYS[1]

    while True:
        end = cur + timedelta(days=MINOR_YEARS[sign_idx] * l1_scale)
        if cur <= target < end:
            l1 = _make_zr_period(1, sign_idx, lot_idx, cur, end, False)
            break
        cur = end
        sign_idx = (sign_idx + 1) % 12

    active: list[ZRPeriod | None] = [l1, None, None, None]
    parent_sign_idx = sign_idx
    parent_start = l1.start
    parent_end = l1.end

    for lvl in range(2, max_level + 1):
        for s_idx, sub in _iter_sub_periods(
            lvl, parent_sign_idx, parent_start, parent_end, lot_idx, None
        ):
            if sub.start <= target < sub.end:
                active[lvl - 1] = sub
                parent_sign_idx = s_idx
                parent_start = sub.start
                parent_end = sub.end
                break

    return ZRSnapshot(
        lot_sign=lot_sign,
        l1=active[0],
        l2=active[1],
        l3=active[2],
        l4=active[3],
    )


def firdaria(
    birth_utc: datetime,
    is_day: bool,
    *,
    end_dt: datetime | None = None,
) -> list[FirdariaPeriod]:
    """Compute Firdaria major and sub-periods from birth up to `end_dt` (default 100 years)."""
    birth = _to_utc(birth_utc)
    limit = (
        _to_utc(end_dt)
        if end_dt is not None
        else birth + timedelta(days=_DEFAULT_HORIZON_YEARS * _SOLAR_YEAR_DAYS)
    )
    if limit <= birth:
        return []

    sequence = _FIRDARIA_DIURNAL if is_day else _FIRDARIA_NOCTURNAL
    out: list[FirdariaPeriod] = []
    cum_days = 0.0
    seq_len = len(sequence)
    idx = 0

    while True:
        major_start = birth + timedelta(days=cum_days)
        if major_start >= limit:
            break
        ruler, years = sequence[idx % seq_len]
        major_days = years * _SOLAR_YEAR_DAYS
        major_end = birth + timedelta(days=cum_days + major_days)
        out.append(
            FirdariaPeriod(
                level=1,
                ruler=ruler,
                sub_ruler=None,
                start=major_start,
                end=major_end,
            )
        )

        if ruler not in _NODES:
            sub_days = major_days / 7.0
            chaldean_start = _CHALDEAN_ORDER.index(ruler)
            for sub_i in range(7):
                sub_start = birth + timedelta(days=cum_days + sub_i * sub_days)
                if sub_start >= limit:
                    break
                sub_end = (
                    major_end
                    if sub_i == 6
                    else birth + timedelta(days=cum_days + (sub_i + 1) * sub_days)
                )
                sub_ruler = _CHALDEAN_ORDER[(chaldean_start + sub_i) % 7]
                out.append(
                    FirdariaPeriod(
                        level=2,
                        ruler=ruler,
                        sub_ruler=sub_ruler,
                        start=sub_start,
                        end=sub_end,
                    )
                )

        cum_days += major_days
        idx += 1

    return out


__all__ = [
    "SIGNS",
    "MINOR_YEARS",
    "DOMICILE_RULERS",
    "ZRPeriod",
    "ZRTimeline",
    "ZRSnapshot",
    "FirdariaPeriod",
    "zodiacal_releasing",
    "zr_at_date",
    "firdaria",
]
