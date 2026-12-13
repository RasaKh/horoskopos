# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""horoskopos-core: permissively licensed astronomy core for horoskopos."""
from __future__ import annotations

import importlib

from .ephem import CorruptData, Ephemeris, FormatError, OutOfRange

_LAZY_MODULES = ("apparent", "ayanamsa", "eclipses", "houses", "lunar", "stars", "time", "vedic")

__all__ = [
    "CorruptData",
    "Ephemeris",
    "FormatError",
    "OutOfRange",
    *_LAZY_MODULES,
]
__version__ = "0.0.1"


def __getattr__(name: str):
    if name in _LAZY_MODULES:
        mod = importlib.import_module(f".{name}", __name__)
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
