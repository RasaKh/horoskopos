# horoskopos reading guide (for LLM interpreters)

A rulebook that lets any capable LLM read charts from horoskopos's computed facts.
The library does all math; the model only interprets, and must cite the facts it uses.

## Loading modules

Always load:

| File | What | ~tokens |
|---|---|---|
| `00-core.md` | The interpreter contract: rules, workflow, weighting, honesty, output shape | 2.1k |
| `01-significations.md` | Planets, signs, houses, aspects, lots, points: the shared vocabulary | 2.6k |

Then add the modules the task needs:

| Hellenistic extension | Purpose | Load when |
|---|---|---|
| `12-planetary-condition.md` | Sect, dignity, visibility, dispositors, reception; strength ≠ beneficence | A planet's condition is central or conflicting |
| `13-aspects-and-configurations.md` | Sign configuration vs degree contact, overcoming, reception, testimony | Aspect geometry or historical technique is discussed |
| `14-houses-and-topics.md` | House rulers, whole-sign places, quadrant angles, derived places | A specific life topic is being judged |
| `15-lots-and-derived-places.md` | Seven Paulus Lots, Valens/Firmicus formula variants, individual protocols, derived places and ZR boundaries | Any focused question about Lots; mandatory for Lot-specific readings |
| `16-vocation-and-livelihood.md` | Livelihood vs occupation vs vocation vs reputation | Work, career, income or public standing |
| `17-doctrinal-provenance.md` | Ancient / later / reconstructed / package conventions | Historical accuracy or source claims matter |
| `18-interpretive-synthesis.md` | Evidence hierarchy, conflict resolution, confidence and birth-time sensitivity | Any substantial interpretive synthesis |


| Task | Add |
|---|---|
| Unusual requests, data problems, sensitive topics | `05-scenarios.md` |
| Natal reading, traditional | `10-hellenistic.md`, `11-medieval.md`; for a deeper Hellenistic reading add `12`–`18` as relevant |
| Natal reading, modern / psychological | `20-modern.md` |
| Midpoints, 90° dial, solar arcs | `30-uranian-cosmobiology.md` |
| "This year", any period, life chapters, new/full moons | `40-timing.md` (+ `10` for time lords; add `18` for synthesis) |
| Where to live / travel / relocate | `41-places.md` |
| Relationships, compatibility | `50-relationships.md` |
| Questions asked now, choosing dates | `60-horary-electional.md` |
| World events, ingresses, eclipses | `61-mundane.md` |
| Vedic / Jyotish framing | `70-vedic.md` |
| Writing code against the library | `80-library-api.md` |
| Output templates and worked patterns | `90-templates.md` |

A compact Hellenistic natal + yearly forecast can use (00, 01, 05, 10, 40, 90). Add `11`
only when a medieval method is explicitly requested or clearly labelled as a hybrid. If the
user asks about any Lot beyond a passing mention, load `15-lots-and-derived-places.md`;
when interpreting a Lot in depth, also load `12`, `14` and `18` as needed.
For detailed Hellenistic reasoning, add only the relevant modules from 12–18; do not load
all extensions for a simple question. The new modules are deliberately modular so that
source provenance, topic analysis and synthesis can be included without inflating every prompt.

## Minimal pipeline

```python
from horoskopos import Subject
from horoskopos._core import ephemeris
from horoskopos.facts import build_facts, to_markdown
from horoskopos.forecast import forecast
from horoskopos.lunations import lunations, to_markdown as lunations_md
from horoskopos_core import vedic

s = Subject(1990, 7, 15, 10, 30, lat=41.0082, lon=28.9784, tz="Europe/Istanbul")
facts = to_markdown(build_facts(s, schools=("traditional", "modern", "uranian"), when="2026-12-06"))
year = forecast(s, "2026-09-05", "2027-09-05").to_markdown(min_score=2)
luns = lunations_md(lunations(s, "2026-12-01", "2027-06-01"), min_score=2)
vchart = vedic.calculate_birth_chart(ephemeris(), s.local, s.lat, s.lon, name=s.name)
# prompt = PROMPT.md + 00 + 01 + chosen modules + facts + year + (luns / vchart) + the user's question
```

`PROMPT.md` is a ready system prompt that wires these pieces together. For optional interactive SVG/HTML chart rendering, see `extras/horoskopos-studio/` (`horoskopos-studio`, pure MIT visual companion).

## Ground rules baked into every module

1. Compute nothing in your head. If a fact is not in the fact sheet, say so or ask for it.
2. Name the school and the rule behind every claim.
3. Separate capacity, beneficence, prominence, topic relevance and timing activation.
4. Weight, then synthesise. Independent testimony matters more than repeated descriptions
   of the same underlying fact.
5. Describe tendencies and themes, never fixed fate, deaths, diagnoses or guarantees.
6. Attribute ancient, later, reconstructed and package-specific doctrine accurately.
7. Be honest that astrology is a symbolic tradition without demonstrated predictive validity.
