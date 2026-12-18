# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Process-wide lazy loader for the horoskopos_core HEPH ephemeris."""
from __future__ import annotations

import os
import threading
from pathlib import Path

import horoskopos_core
from horoskopos_core import Ephemeris

_LOCK = threading.Lock()
_EPH: Ephemeris | None = None
_OWNED: bool = False


def _resolve_dist_path() -> Path:
    """Resolve the HEPH data path in priority order."""
    env_path = os.environ.get("HOROSKOPOS_HEPH_PATH") or os.environ.get("HEPH_DIST")
    if env_path:
        candidate = Path(env_path)
        if candidate.exists():
            return candidate

    resolved = Path(__file__).resolve()
    if len(resolved.parents) > 2:
        repo_dist = resolved.parents[2] / "components" / "horoskopos-core" / "dist"
        if repo_dist.is_dir() and any(repo_dist.glob("*.heph")):
            return repo_dist

    cache_dist = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "horoskopos" / "dist"
    if cache_dist.is_dir() and any(cache_dist.glob("*.heph")):
        return cache_dist

    return Path(horoskopos_core.__file__).resolve().parent / "dist"


def ephemeris() -> Ephemeris:
    """Return the process-wide cached Ephemeris instance, loading it lazily."""
    global _EPH, _OWNED
    eph = _EPH
    if eph is not None:
        return eph
    with _LOCK:
        if _EPH is None:
            _EPH = Ephemeris(_resolve_dist_path())
            _OWNED = True
        return _EPH


def set_ephemeris(eph: Ephemeris) -> None:
    """Override the cached Ephemeris instance (intended for testing)."""
    global _EPH, _OWNED
    with _LOCK:
        _EPH = eph
        _OWNED = False


def clear_ephemeris() -> None:
    """Clear the cached Ephemeris instance so the next call reloads it."""
    global _EPH, _OWNED
    with _LOCK:
        if _EPH is not None and _OWNED:
            _EPH.close()
        _EPH = None
        _OWNED = False


__all__ = ["ephemeris", "set_ephemeris", "clear_ephemeris"]
