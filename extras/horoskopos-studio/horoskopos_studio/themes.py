# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Visual themes, canonical astrological glyphs, and XML escaping for horoskopos-studio."""

from __future__ import annotations

import html as _html
from typing import Any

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

SIGN_ABBR: dict[str, str] = {
    "Aries": "Ari",
    "Taurus": "Tau",
    "Gemini": "Gem",
    "Cancer": "Can",
    "Leo": "Leo",
    "Virgo": "Vir",
    "Libra": "Lib",
    "Scorpio": "Sco",
    "Sagittarius": "Sag",
    "Capricorn": "Cap",
    "Aquarius": "Aqu",
    "Pisces": "Pis",
}

SIGN_GLYPHS: dict[str, str] = {
    "Aries": "♈",
    "Taurus": "♉",
    "Gemini": "♊",
    "Cancer": "♋",
    "Leo": "♌",
    "Virgo": "♍",
    "Libra": "♎",
    "Scorpio": "♏",
    "Sagittarius": "♐",
    "Capricorn": "♑",
    "Aquarius": "♒",
    "Pisces": "♓",
}

SIGN_ELEMENTS: dict[str, str] = {
    "Aries": "fire",
    "Taurus": "earth",
    "Gemini": "air",
    "Cancer": "water",
    "Leo": "fire",
    "Virgo": "earth",
    "Libra": "air",
    "Scorpio": "water",
    "Sagittarius": "fire",
    "Capricorn": "earth",
    "Aquarius": "air",
    "Pisces": "water",
}

PLANET_GLYPHS: dict[str, str] = {
    "Sun": "☉",
    "Moon": "☽",
    "Mercury": "☿",
    "Venus": "♀",
    "Mars": "♂",
    "Jupiter": "♃",
    "Saturn": "♄",
    "Uranus": "♅",
    "Neptune": "♆",
    "Pluto": "♇",
    "North Node": "☊",
    "South Node": "☋",
    "Lilith": "⚸",
    "Chiron": "⚷",
    "Ceres": "⚳",
    "Pallas": "⚴",
    "Juno": "⚵",
    "Vesta": "⚶",
    "Pholus": "⯛",
}

VEDIC_ABBR: dict[str, str] = {
    "Sun": "Su",
    "Moon": "Mo",
    "Mars": "Ma",
    "Mercury": "Me",
    "Jupiter": "Ju",
    "Venus": "Ve",
    "Saturn": "Sa",
    "Rahu": "Ra",
    "Ketu": "Ke",
}

ASPECT_GLYPHS: dict[str, str] = {
    "conjunction": "☌",
    "sextile": "⚹",
    "square": "□",
    "trine": "△",
    "opposition": "☍",
}

LOT_GLYPHS: dict[str, str] = {
    "Fortune": "⊗",
    "Spirit": "◈",
    "Eros": "◇",
    "Necessity": "◇",
    "Courage": "◇",
    "Victory": "◇",
    "Nemesis": "◇",
}

THEMES: dict[str, dict[str, Any]] = {
    "astrolabe": {
        "name": "astrolabe",
        "label": "Celestial Astrolabe",
        "mode": "dark",
        "canvas": "#0e1118",
        "panel": "#141822",
        "elevated": "#1a202d",
        "border": "#2c3242",
        "hairline": "#2c3242",
        "gold_hairline": "#b89652",
        "accent": "#d6b267",
        "ink": "#f0ece2",
        "muted": "#959db0",
        "transit": "#78a8d8",
        "elements": {
            "fire": "#e87a5d",
            "earth": "#7ab886",
            "air": "#74b3dc",
            "water": "#9684d9",
        },
        "aspects": {
            "conjunction": "#f2c97d",
            "trine": "#58c99a",
            "sextile": "#5ea8e6",
            "square": "#e6676b",
            "opposition": "#d95b8a",
        },
        "wheel_bg": "#10141e",
        "wheel_ring": "#181e2c",
        "degree_tick": "#535d76",
        "cusp_line": "#384158",
        "angle_line": "#d6b267",
        "retrograde": "#d96b6b",
    },
    "manuscript": {
        "name": "manuscript",
        "label": "Classical Manuscript",
        "mode": "light",
        "canvas": "#f5efe2",
        "panel": "#faf6ec",
        "elevated": "#eee6d4",
        "border": "#c7bba4",
        "hairline": "#c7bba4",
        "gold_hairline": "#8c5c1a",
        "accent": "#9e2a2b",
        "ink": "#1f1a15",
        "muted": "#5f5548",
        "vermilion": "#9e2a2b",
        "ultramarine": "#23577a",
        "sage": "#3b6e4c",
        "ochre": "#8c5c1a",
        "transit": "#23577a",
        "elements": {
            "fire": "#a93226",
            "earth": "#3b6e4c",
            "air": "#8c5c1a",
            "water": "#23577a",
        },
        "aspects": {
            "conjunction": "#8c5c1a",
            "trine": "#3b6e4c",
            "sextile": "#23577a",
            "square": "#9e2a2b",
            "opposition": "#7b241c",
        },
        "wheel_bg": "#faf6ec",
        "wheel_ring": "#f1e8d6",
        "degree_tick": "#837562",
        "cusp_line": "#b0a189",
        "angle_line": "#9e2a2b",
        "retrograde": "#9e2a2b",
    },
}


def xml_escape(text: Any) -> str:
    """Escape text for safe embedding inside SVG/XML attributes and nodes."""
    return _html.escape(str(text), quote=True)


__all__ = [
    "SIGNS",
    "SIGN_ABBR",
    "SIGN_GLYPHS",
    "SIGN_ELEMENTS",
    "PLANET_GLYPHS",
    "VEDIC_ABBR",
    "ASPECT_GLYPHS",
    "LOT_GLYPHS",
    "THEMES",
    "xml_escape",
]
