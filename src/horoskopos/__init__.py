# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""horoskopos - 100% MIT clean-room DE441/HEPH2 + ERFA astrology library.

Quick start::

    from horoskopos import Subject, capabilities
    s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul")
    s.positions()          # planetary, lunar node, Lilith, asteroid & centaur positions
    s.houses()             # 26 house systems + planet-on-first
    capabilities()         # every native MIT capability across horoskopos and horoskopos_core
"""

from horoskopos.capabilities import CAPABILITIES, Capability, capabilities
from horoskopos.subject import HOUSE_SYSTEMS, PolarHousesError, Position, Settings, Subject

__version__ = "0.1.0"

__all__ = [
    "Subject",
    "Settings",
    "Position",
    "PolarHousesError",
    "HOUSE_SYSTEMS",
    "Capability",
    "CAPABILITIES",
    "capabilities",
    "__version__",
]
