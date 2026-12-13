# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""The one house-placement rule every engine uses.

Delegates directly to ``horoskopos_core.houses.house_index`` (direction-aware
winding for reversed polar cusps, non-monotonic folds, and coinciding cusps).
"""

from __future__ import annotations

from horoskopos_core.houses import house_index as _core_house_index


def house_index(longitude: float, cusps) -> int:
    """1-based house number for ``longitude`` given 12 cusp longitudes."""
    cusps = list(cusps)
    if len(cusps) != 12:
        raise ValueError(f"house_index needs 12 cusps, got {len(cusps)}")
    return _core_house_index(longitude % 360.0, cusps)
