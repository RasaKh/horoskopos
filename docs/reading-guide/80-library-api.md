# 80 · Library API for interpreters and agents

`horoskopos` and `horoskopos_core` are licensed under **PolyForm Noncommercial 1.0.0** and run natively on the clean-room DE441/`HEPH2` + ERFA engine (`numpy`, `pyerfa`, `tzdata`).

Every snippet here is executed in order by `tests/test_docs_examples.py`.

## Inputs

```python
from horoskopos import Subject

s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul",
            name="Example",
            house_system="P",       # any of 26 house letters, or "Sun on first" etc.
            zodiac="tropical",      # or "sidereal" + ayanamsa="LAHIRI"
            node="true", lilith="mean", perspective="geocentric")
pos = s.positions()
cusps = s.houses()
ang = s.angles()
```

Local time + IANA time zone; historical DST is handled by the tz database. If the user
gives only a city, ask for or look up coordinates; do not guess a time zone.

## Houses and polar handling

```python
from horoskopos import PolarHousesError

sun_house = s.house_of(pos["Sun"].lon)
placements_q = s.house_placements()        # direction-aware across all 26 systems
try:
    Subject(1990, 7, 15, 0, 0, lat=69.65, lon=18.96, tz="Europe/Oslo", house_system="P").houses()
except PolarHousesError:
    s_polar = Subject(1990, 7, 15, 0, 0, lat=69.65, lon=18.96, tz="Europe/Oslo",
                      house_system="C")
    polar_rev = s_polar.houses_reversed()  # True when polar cusps run backwards; house_of() winds accurately
```

## Facts for interpretation

```python
from horoskopos.facts import build_facts, to_markdown, to_json

f = build_facts(s, schools=("traditional", "modern", "uranian"), when="2026-12-06T12:00")
text = to_markdown(f)        # compact Markdown for the LLM context
data = to_json(f)            # full structured JSON
```

## Traditional doctrine & time lords

```python
import datetime as dt
from horoskopos.traditional import Traditional
from horoskopos.timelords import firdaria, zodiacal_releasing, zr_at_date

t = Traditional(s)
t.aspects(mode="sign")                       # whole-sign aspects, overcoming, applying
t.aspects(mode="degree", orbs="moiety")      # medieval moieties; out_of_sign flagged
t.aspects(mode="degree", orbs="modern", include_outer=True)
t.aversions(); t.dignities(); t.solar_phase(); t.sect()
lots = t.lots()
t.house_rulers(); t.receptions(); t.dispositors(); t.testimonies(); t.enclosures()
fird = firdaria(s.utc, t.is_day)
zr = zodiacal_releasing(s.utc, lots["Fortune"], max_level=2)
snap = zr_at_date(s.utc, lots["Fortune"], dt.datetime(2026, 12, 6, 12, 0, tzinfo=dt.timezone.utc))
```

## Timing

```python
from horoskopos.forecast import forecast

fc = forecast(s, "2026-07-15", "2027-07-15",
              location=(41.0082, 28.9784),   # where returns are cast (default: birthplace)
              include_mars=False, monthly_profections=True, lunar_returns=False)
md = fc.to_markdown(min_score=2)             # events + strongest windows
windows = fc.clusters(window_days=30, n=5)
top = fc.top(10)
```

## Lunations

```python
from horoskopos.lunations import lunations, progressed_lunation, to_markdown as lunations_md

ls = lunations(s, "2026-12-01", "2027-06-01", location=(41.0082, 28.9784), phase_returns=False)
lun_text = lunations_md(ls, min_score=2)
pl = progressed_lunation(s, "2026-12-06")     # phase, last/next progressed new & full moon
```

## Places

```python
r = s.relocated(52.52, 13.405)               # same instant, Berlin: new angles/houses
reloc_angles = r.angles()
```

## Relationships

```python
from horoskopos.relationships import synastry, composite, davison, to_markdown as rel_md

partner = Subject(1992, 11, 3, 18, 15, lat=51.5074, lon=-0.1278, tz="Europe/London", name="Partner")
syn = synastry(s, partner)
syn_text = rel_md(syn)
comp = composite(s, partner, midpoint_method="near")
dav = davison(s, partner)
```

## Vedic charts and capability discovery

```python
from horoskopos import capabilities
from horoskopos._core import ephemeris
from horoskopos_core import vedic
from horoskopos_core.eclipses import find_eclipses
from horoskopos_core.time import julday

eph = ephemeris()
vchart = vedic.calculate_birth_chart(eph, s.local, s.lat, s.lon, name=s.name)
d1_planets = vchart.d1_chart.planets
d9_asc = vchart.divisional_charts["d9"].ascendant.sign
tithi_name = vchart.panchanga.tithi
sav_aries = vchart.ashtakavarga.sav["Aries"]
cur_md = list(vchart.dashas.current.get("mahadashas", {}).keys())

eclipses_2026 = find_eclipses(eph, julday(2026, 1, 1, 0.0), julday(2027, 1, 1, 0.0))
events_caps = [c.name for c in capabilities("events")]
```

## Package thresholds

- **Solar phase** (`Traditional.solar_phase()`): cazimi `≤ 17/60°` (~`0.283°`), combust `≤ 8.5°`, under the beams `≤ 15°`.
- **Enclosure** (`Traditional.enclosures(limit=7.0)`): `≤ 7°` on both sides (body or Ptolemaic ray).
- **Midpoints** (`facts.midpoint_hits(s, orb=1.5)`): `≤ 1.5°` on the 90° dial.
- **Fixed stars** (`facts.star_contacts(s, orb=1.0)`): `≤ 1°` (conjunctions; oppositions to `ASC`/`MC`).
- **Birth-time sensitivity** (`facts.sensitivity(s, max_minutes=360)`): checks ±`360` minutes (±6 hours); `None` means no sign change within ±6 hours and does not mean zero sensitivity.

## Optional visual companion (`horoskopos-studio`)

For interactive SVG/HTML chart rendering outside the core library, install the optional studio package:

```bash
pip install -e extras/horoskopos-studio
horoskopos-studio --help
```

## Known limits (tell the user when relevant)

- Western `horoskopos.Subject` supports tropical and 23 sidereal ayanamsas (`LAHIRI`, `TRUE_CITRA`, `FAGAN_BRADLEY`, `RAMAN`, `KRISHNAMURTI`, etc.); full Jyotisha charts (D1–D60 divisional charts, panchanga, shadbala, ashtakavarga, Vimshottari dashas) live in `horoskopos_core.vedic`.
- Quadrant houses fail at some polar moments (`PolarHousesError`; pass `polar_fallback="O"`).
- Astrocartography maps, parans, and local-space lines are not included in `horoskopos`.
