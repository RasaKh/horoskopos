# horoskopos

Astrology library under **PolyForm Noncommercial 1.0.0** built on a `HEPH2` ephemeris core (`horoskopos_core`, a chunked binary ephemeris format bundled in `.heph` files under `src/horoskopos_core/dist/`) using JPL DE441 and ERFA, with `numpy`, `pyerfa`, and `tzdata` as its only runtime dependencies. It provides Western chart geometry (`Subject`, 26 house systems including planet-on-first, 23 ayanamsas), traditional doctrine (`Traditional`), time lords (`timelords`), LLM fact sheets (`facts`), unified timelines (`forecast`), lunation analysis (`lunations`), a Vedic engine (`horoskopos_core.vedic`), and a modular LLM reading guide (`docs/reading-guide/`).

## Install

Requires Python `>=3.11`:

```bash
pip install -e .
```

```python
from horoskopos import Subject, capabilities

s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul",
            house_system="P", zodiac="tropical", node="true", lilith="mean")

s.positions()["Moon"]        # Position(lon, lat, distance, speed, ra, dec, sign, degree, retrograde)
s.houses(); s.angles()       # 12 cusps (or 36 Gauquelin sectors for "G"); ASC MC DSC IC Vertex East Point ARMC
s.house_placements()         # direction-aware winding (handles reversed polar cusps)
s.relocated(52.52, 13.405)   # same UTC instant, new place

capabilities("predictive")   # capability registry across horoskopos & horoskopos_core

from horoskopos.traditional import Traditional
t = Traditional(s)
t.aspects(mode="sign")       # whole-sign (Hellenistic): aversions, overcoming, applying
t.aspects(mode="degree")     # moieties or modern orbs; out-of-sign hits flagged
t.dignities(); t.sect(); t.solar_phase(); t.lots(); t.receptions(); t.testimonies()

from horoskopos.timelords import firdaria, zodiacal_releasing
firdaria(s.utc, t.is_day)
zodiacal_releasing(s.utc, t.lots()["Fortune"], max_level=3)

from horoskopos.facts import build_facts, to_markdown
print(to_markdown(build_facts(s, when="2026-12-06")))   # LLM-ready fact sheet

from horoskopos.forecast import forecast
fc = forecast(s, "2026-09-05", "2027-09-05", location=(41.01, 28.98))
print(fc.to_markdown(min_score=2))                      # ranked timeline + strongest windows

from horoskopos.lunations import lunations, progressed_lunation
lunations(s, "2026-12-01", "2027-06-01", location=(41.01, 28.98))   # new/full moons vs natal chart
progressed_lunation(s, "2026-12-06")                               # ~29.5-year progressed cycle
```

## Clean-room core

Horoskopos was originally prototyped by merging Kerykeion, Stellium, and Immanuel over Swiss Ephemeris. Because those projects use AGPL-3.0, the combined library was copyleft. To ship without copyleft code or external runtime ephemeris bindings, we wrote the astronomy core and traditional timing engines from primary published astronomical and historical literature. The astronomy core covers DE441/sb441-n16 `HEPH2`, ERFA, Simon/Chapront lunar theory, USNO/SMH/Espenak–Meeus Delta-T, Hipparcos stars, all 26 house systems, and Besselian eclipses; the timing engines implement Vettius Valens Zodiacal Releasing and Abu Ma'shar Firdaria.

All calculations were cross-validated against Swiss Ephemeris before removing the AGPL code and dependencies.

## Reading guide for LLMs

`docs/reading-guide/` is a modular rulebook any LLM can read alongside the output of `horoskopos.facts.build_facts`: a core contract (`00-core.md`), shared significations (`01-significations.md`), a scenario playbook (`05-scenarios.md`), and modules for Hellenistic, medieval, modern, Uranian, timing, places, relationships, horary/electional, mundane, and Vedic work, plus API notes (`80-library-api.md`) and output templates (`90-templates.md`). See [`docs/reading-guide/PROMPT.md`](docs/reading-guide/PROMPT.md) for wiring a prompt.

## Layout

| Path | What |
|---|---|
| `src/horoskopos/__init__.py` | Top-level exports (`Subject`, `Settings`, `Position`, `PolarHousesError`, `HOUSE_SYSTEMS`, `capabilities`, `CAPABILITIES`) |
| `src/horoskopos/subject.py` | `Settings`, `Subject`, `Position`, `horoskopos_core`-backed positions/houses/angles, relocation |
| `src/horoskopos/timelords.py` | Zodiacal Releasing (Valens L1–L4) and Firdaria (Abu Ma'shar) |
| `src/horoskopos/capabilities.py` | Registry of capabilities across `horoskopos` and `horoskopos_core` |
| `src/horoskopos/traditional.py` | Sign/degree aspect modes, dignity tables, sect, solar phase, Hermetic lots, receptions, testimony |
| `src/horoskopos/facts.py` | Chart → Markdown/JSON fact sheet for interpreters (birth-time sensitivity, fixed stars, midpoints, time lords) |
| `src/horoskopos/lunations.py` | New/full moons against the natal chart, house axes, eclipse flags, lunation charts, time-lord links, progressed lunation |
| `src/horoskopos/forecast.py` | Profections, firdaria, releasing, transits, stations, ingresses, eclipses, returns, progressions, solar arc → ranked timeline |
| `src/horoskopos_core/` | `HEPH2` reader, ERFA apparent-position pipeline, time scales, lunar nodes/apogees, 26 house systems, 43 Hipparcos stars, Besselian eclipses, 23 ayanamsas, and `horoskopos_core.vedic`; `dist/` ships the 15 default `.heph` files (+ 3 `.plan.json`) |
| `components/horoskopos-core/` | Standalone canonical core (`v0.4.0`): C reader (`libheph`), tests, build tools, format docs, and the 60-file multi-millennia `.heph` tileset in `dist/` (+ 3 `.plan.json`) |
| `extras/horoskopos-studio/` | Optional SVG/HTML visual chart studio and local web server |

Standard wheels ship the 15-file ephemeris in `src/horoskopos_core/dist/` to keep package size small. The extended 60-file multi-millennia `.heph` tileset in `components/horoskopos-core/dist/` can be packed or fetched with `tools/tiles_release.py` (resolved via `HOROSKOPOS_HEPH_PATH` or `~/.cache/horoskopos/dist`).

## Visual Studio (`extras/horoskopos-studio/`)

`extras/horoskopos-studio/` provides standalone Western natal/bi-wheel and Vedic (North/South, D1/D9) SVG renderers, a zero-CDN self-contained interactive HTML workspace (with an animated transit time-scrubber, Hellenistic time-lords, and Vedic dashas), and a stdlib local HTTP server (`horoskopos-studio serve`). See [`extras/horoskopos-studio/README.md`](extras/horoskopos-studio/README.md).

## House systems & polar handling

- `Subject` and `horoskopos_core.houses` support all 26 house systems (`HOUSE_SYSTEMS`, including `P` for Placidus, `K` for Koch, `I`/`i` for Sunshine, `O` for Porphyry, and `G` for 36 Gauquelin sectors) plus `"<Planet> on first"` (e.g. `"Sun on first"`).
- Inside the polar circles, quadrant systems such as Campanus (`C`) can produce cusps running backwards along the ecliptic; `house_index` uses direction-aware winding so placements remain exact.
- Systems undefined at extreme polar latitudes/moments (`P` Placidus, `K` Koch, `I`/`i` Sunshine, `G` Gauquelin 36-sector) raise `PolarHousesError` unless a fallback such as Porphyry (`O`) is set via `Subject(..., polar_fallback="O")`.

## DE441 core & Vedic engine

`horoskopos_core` can be used directly without `Subject`:

```python
from datetime import datetime, timezone
from horoskopos_core import Ephemeris, vedic
from horoskopos_core.apparent import apparent

eph = Ephemeris("src/horoskopos_core/dist/")
p = apparent(eph, "mars", 2460000.5)                     # TT Julian date
p_sid = apparent(eph, "sun", 2460000.5, ayanamsa="TRUE_CITRA")
print(p.lon, p.lat, p.dist, p.ra, p.dec)
print(eph.coverage("chiron"))

vchart = vedic.calculate_birth_chart(eph, datetime(1990, 7, 15, 7, 30, tzinfo=timezone.utc), 41.0082, 28.9784)
```

`Ephemeris(...)` takes one or more `.heph` files or directories (such as `src/horoskopos_core/dist/`, whereas `Subject` resolves the bundled ephemeris path automatically). `horoskopos_core` reads `HEPH2` files generated from JPL DE441 and small-body data, provides UT/TT/ΔT conversion (`horoskopos_core.time`), apparent positions across all 4 perspectives (`geocentric`, `topocentric`, `heliocentric`, `barycentric`) and 3 modes (`apparent`, `true`, `astrometric`) in `horoskopos_core.apparent`, lunar nodes and Lilith (`horoskopos_core.lunar`), 26 house systems (`horoskopos_core.houses`), 43 fixed stars (`horoskopos_core.stars`), solar/lunar eclipses (`horoskopos_core.eclipses`), 23 ayanamsas (`horoskopos_core.ayanamsa`), and `horoskopos_core.vedic` (D1–D60 divisional charts, panchanga, shadbala, ashtakavarga, Vimshottari dashas). See [`components/horoskopos-core/README.md`](components/horoskopos-core/README.md) and [`components/horoskopos-core/docs/ephemeris-format.md`](components/horoskopos-core/docs/ephemeris-format.md).

## Tests

```bash
pip install -e '.[dev]'
pytest -q                                    # runs tests/
HEPH_DIST=src/horoskopos_core/dist pytest -q components/horoskopos-core/tests/
```

## License

Original Horoskopos code is licensed under **PolyForm Noncommercial 1.0.0** (see [`LICENSE`](LICENSE)): free for personal, educational, and noncommercial use; contact the author for commercial licenses. Third-party MIT-licensed components (`horoskopos_core.vedic`, derived from `northtara/jyotishganit`, and `components/horoskopos-core/c/third_party/jsmn.h`) are documented in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
