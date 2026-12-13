# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""horoskopos-studio — interactive SVG/HTML astrology chart studio on horoskopos."""

from __future__ import annotations

from typing import Any

from .data import chart_payload, transit_snapshot
from .themes import THEMES

__version__ = "0.1.0"

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "render_natal_svg": (".svg", "render_natal_svg"),
    "render_biwheel_svg": (".svg", "render_biwheel_svg"),
    "render_synastry_svg": (".svg", "render_synastry_svg"),
    "render_vedic_svg": (".svg", "render_vedic_svg"),
    "render_html": (".html", "render_html"),
    "serve_studio": (".server", "serve_studio"),
}

__all__ = [
    "THEMES",
    "chart_payload",
    "transit_snapshot",
    "render_natal_svg",
    "render_biwheel_svg",
    "render_synastry_svg",
    "render_vedic_svg",
    "render_html",
    "serve_studio",
]


def __getattr__(name: str) -> Any:
    if name in _LAZY_EXPORTS:
        from importlib import import_module

        mod_name, attr_name = _LAZY_EXPORTS[name]
        mod = import_module(mod_name, __name__)
        return getattr(mod, attr_name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
