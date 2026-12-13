# horoskopos-studio

Standalone interactive SVG, self-contained HTML workspace, and local web server for `horoskopos`.

It uses only `horoskopos` and the Python standard library, with zero external network or CDN links: all fonts, themes, glyphs, SVG geometry, and client-side transit interpolation are bundled inline. Two built-in themes are included: `astrolabe` (*Celestial Astrolabe*, dark obsidian and brass gold) and `manuscript` (*Classical Manuscript*, warm parchment with vermilion and ultramarine).

## Install

Requires Python `>=3.11`. From the repository root:

```bash
pip install -e .
pip install -e extras/horoskopos-studio
```

## Python API

`render_natal_svg`, `render_biwheel_svg`, `render_vedic_svg`, and `render_html` return SVG or HTML strings:

- `render_natal_svg`: `aspect_mode` accepts `"degree"` (moiety orbs), `"modern"`, or `"sign"`.
- `render_vedic_svg`: `style` accepts `"north"` or `"south"`, and `divisional` accepts `"d1"` or `"d9"`.
- `serve_studio(...)`: starts the local HTTP server and blocks until stopped (Ctrl+C).

```python
from horoskopos import Subject
from horoskopos_studio import (
    render_natal_svg,
    render_biwheel_svg,
    render_vedic_svg,
    render_html,
    serve_studio,
)

s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul", name="Sample")

# Standalone SVG strings
natal_svg = render_natal_svg(s, theme="astrolabe", aspect_mode="degree")
biwheel_svg = render_biwheel_svg(s, transit_dt="2026-12-13T12:00:00+03:00", theme="manuscript")
vedic_svg = render_vedic_svg(s, style="north", divisional="d1", theme="astrolabe")

# Self-contained offline HTML workspace (with ±180d daily & ±7d hourly transit keyframes)
html_doc = render_html(s, theme="astrolabe")

# Local interactive web studio (live DE441 chart & transit recalculation; blocks until Ctrl+C)
serve_studio(s, host="127.0.0.1", port=8765, theme="astrolabe")
```

## CLI

Run commands via `horoskopos-studio` or `python -m horoskopos_studio ...`. For `svg`, `--view` accepts `natal`, `biwheel`, `vedic-north`, and `vedic-south`; common chart flags such as `--house`, `--zodiac`, and `--ayanamsa` work across `svg`, `html`, and `serve`:

```bash
# Render Western and Vedic SVG charts
horoskopos-studio svg --date 1990-07-15 --time 10:30 --lat 41.0082 --lon 28.9784 --tz Europe/Istanbul -o natal.svg
horoskopos-studio svg --date 1990-07-15 --time 10:30 --lat 41.0082 --lon 28.9784 --tz Europe/Istanbul --view biwheel --transit 2026-12-13T12:00 --theme manuscript -o biwheel.svg
horoskopos-studio svg --date 1990-07-15 --time 10:30 --lat 41.0082 --lon 28.9784 --tz Europe/Istanbul --view vedic-north --divisional d9 -o navamsa.svg

# Self-contained offline HTML studio
horoskopos-studio html --date 1990-07-15 --time 10:30 --lat 41.0082 --lon 28.9784 --tz Europe/Istanbul -o chart.html

# Local interactive server (http://127.0.0.1:8765/)
horoskopos-studio serve --date 1990-07-15 --time 10:30 --lat 41.0082 --lon 28.9784 --tz Europe/Istanbul
```

## Features

Static `.svg` exports:
- Western natal and bi-wheel SVGs place the ASC at 9 o'clock with a counter-clockwise zodiac, angular collision-avoidance spreading (`PAVA`, Pool Adjacent Violators projection) with leader ticks, midpoint numbering that handles cusps running backwards inside polar circles, 36-sector Gauquelin support, and a Hermetic Lots ring.
- Vedic SVGs render North Indian diamond (`north`) and South Indian square (`south`) layouts for D1 Rashi and D9 Navamsa.

Interactive HTML exports and local web studio:
- The Vedic tab adds Panchanga, Shadbala Rupas, a Sarvashtakavarga strip, and expandable Vimshottari Dashas (`Mahadasha / Antardasha / Pratyantardasha`).
- The Hellenistic and Inspector tabs cover sect, essential dignities and Lilly scores, solar phase, receptions, testimonies, 7 Hermetic lots, annual and monthly profections, Zodiacal Releasing (Fortune and Spirit L1–L4 with `Peak`, `Angular`, and `Loosing of Bond` badges), Firdaria timelines, and fixed star contacts.
- The transit time-scrubber provides client-side interpolation in offline HTML exports (`±180d` daily, `±7d` hourly) and exact on-demand JPL DE441 recalculation via `POST /api/transit` when running `serve`, with 1-click static `.svg` export in both offline and server modes.
