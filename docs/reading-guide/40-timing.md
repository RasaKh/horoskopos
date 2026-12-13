# 40 · Timing for years, periods and life chapters

Use with `00`, `01`, `10` (time lords) and the output of `forecast()` plus the fact
sheet's `time_lords`. The governing principle across schools:

> **The natal chart describes the topics and capacities within the chosen symbolic system.
> Time lords identify periods of emphasis; transits and other triggers may sharpen them.
> These are interpretive conventions, not guarantees that an event will occur.**

## 1. The layered method (do it in this order)

1. **Life chapter** (years–decades): in a Hellenistic-focused reading, begin with zodiacal
   releasing L1 from Spirit and Fortune. Add firdaria only in a Persian/medieval hybrid;
   add progressed Moon and outer-planet cycles only in a modern hybrid.
2. **The year**: annual profection and ZR L2; add firdaria sub-period, solar return,
   progressed Moon aspects or solar-arc hits only when the selected timing mode includes them.
3. **The season / month**: ZR L3 and relevant traditional transits; add monthly profections,
   stations, eclipses and lunar returns only when computed and requested.
4. **Days**: ZR L4 or fast-planet triggers only when asked and when the timing data is available.
5. **Convergence**: `Forecast.clusters()` finds grouped windows, not proof of independent
   confirmation. Check dependencies among the contributing techniques before interpreting.

## 2. Annual profections

Primary Hellenistic annual technique:

- Each birthday the ASC "moves" one sign: age 0 = 1st house sign, age 1 = 2nd, … age 12 =
  1st again (ages 12, 24, 36, 48, 60, 72 are 1st-house years).
- **Year house** = the life topic emphasised. **Lord of the year** = the domicile lord of
  that sign; its natal condition says how the year's topic goes, and anything that touches
  the lord of the year (transits, eclipses, returns) is magnified.
- **Natal planets in the profected sign** are activated for that year.
- Monthly profections: one sign per ~30.4 days from the birthday (library default); some
  use 28-day months. Minor; use for "which months" questions.
- Profections can be run from other points (MC for career, Moon for body, Fortune for
  money). The library profects the ASC; mention others only if computed.

## 3. Zodiacal releasing (Valens)

- Periods by sign, starting from the lot's sign, using the minor years of each sign's
  lord: Aries/Scorpio 15, Taurus/Libra 8, Gemini/Virgo 20, Cancer 25, Leo 19,
  Sagittarius/Pisces 12, Capricorn 27, Aquarius 30 (360-day years).
- **Fortune** = body, health, material circumstances, the environment.
  **Spirit** = career, action, intentions, reputation.
- **Peaks**: periods in signs angular **to Fortune** (Valens measures angularity from
  Fortune for both lots): 10th from Fortune strongest, then 1st, 7th, 4th. Peak periods
  are times of prominence and activity (not necessarily pleasure).
- **Loosing of the bond**: when sub-periods would return to the major sign, they jump to
  the opposite sign; marks a major turning point or reversal of direction.
- Read the period sign's natal house, planets in it (activated), and its ruler's condition.
  Benefics in the period sign = support; malefics = challenge; a well-placed ruler helps.
- Levels: L1 years–decades, L2 months–years, L3 weeks–months, L4 days–weeks.

## 4. Firdaria (Persian / medieval)

- Fixed sequence of planetary periods (Abu Ma'shar preset in the library): by day from the
  Sun (Sun 10, Venus 8, Mercury 13, Moon 9, Saturn 11, Jupiter 12, Mars 7, nodes 3 + 2),
  by night from the Moon in the same rotating order. Sub-periods divide each among the planets.
- Read the period lord's natal condition and house rulerships: a well-placed lord's period
  delivers its topics well. The sub-lord adds the second topic.
- Firdaria belongs to Persian/medieval transmission, not the Hellenistic core. It can be
  combined with Hellenistic profections or releasing in a hybrid traditional forecast, but
  label the combination explicitly. Agreement between methods is useful only after noting
  that they are different traditions and may not be statistically independent.

## 5. Transits

Keep traditional and modern transit layers separate. In a Hellenistic-only forecast, prioritise
traditional planets and the time-lord context; do not import Uranus, Neptune or Pluto as if
they were ancient rulers. If the user requests a hybrid forecast, label the outer planets as
modern additions.

Rules of weight in the hybrid engine:
- Slow movers matter over longer windows: Saturn and Jupiter in traditional work; Pluto,
  Neptune and Uranus only in a clearly labelled modern layer. Mars can mark shorter periods;
  Sun, Venus and Mercury are fast triggers.
- Targets matter most when they are angles, luminaries, the chart ruler, the lord of the
  year, or an active time lord (`forecast` applies these bonuses and says why).
- **Multiple passes** (retrograde loops) describe one process: first pass = opening, second
  = review/complication, third = resolution. The forecast labels "pass k/n".
- **Stations** on a natal point (within ~1–2°) intensify that point for weeks.
- **Ingresses** into a natal (whole-sign) house shift the planet's topic emphasis for the
  whole stay (Saturn ~2.5 years, Jupiter ~1 year).
- In-sign aspects count fully; out-of-sign degree hits are weaker in traditional work
  (the forecast halves their score and says so).
- Meaning = transiting planet's nature × natal point's significations × houses involved
  (both the transiting planet's natal house of transit and the houses ruled by the natal point).

## 6. Life cycles (mixed traditional and modern techniques; label the layer)

| Cycle | Ages | Theme |
|---|---|---|
| Jupiter return | 12, 24, 36, 48, 60, 72, 84 | growth cycle renewal, new horizons |
| Saturn square / opposition | ~7, 14–15, 21–22 | structure tests in youth |
| Saturn return | ~29–30, ~58–59, ~88 | maturity, accountability, restructuring of life |
| Nodal return | ~18.6, 37, 56, 74 | direction, alliances |
| Uranus square / opposition | ~20–21 / ~40–42 | modern outer-planet cycle; optional |
| Neptune square | ~40–42 | modern outer-planet cycle; optional |
| Pluto square | varies strongly by generation | modern outer-planet cycle; optional |
| Chiron return | ~50 | modern minor-body cycle; optional |
| Progressed lunar return | ~27–28, ~55 | emotional cycle restart |

## 7. Solar returns (revolutions)

- The chart for the moment the Sun returns to its natal degree each year.
- **Location**: traditional practice casts it for the birthplace or the place of residence
  at the birthday (both used; Abu Ma'shar used where the native is). Modern "solar return
  travel" moves the birthday location deliberately (see `41-places.md`). The library casts
  it for `location=` (default: birthplace). Always state which.
- Read: return ASC sign and which natal house it falls in (strong emphasis on that topic),
  planets on the return angles, the return Moon, return lord of the ASC, planets in the
  natal profected sign, and contacts between return planets and natal points (note:
  `forecast()`'s `return_chart()` computes the return ASC, MC, return house placements,
  natal house overlays, angular planets, and return ASC lord, but does **not** compute
  return-to-natal cross-aspects; only cite cross-aspects if computed separately).
- Combine with the profection: if the return ASC is in the profected sign, or the lord of
  the year is angular in the return, the year's topic is doubly emphasised.

## 8. Progressions and directions

Use as modern or hybrid layers unless a specific traditional direction is named:

- **Secondary progressions** (day-for-a-year): the progressed Moon's sign/house (~2.5-year
  emotional chapters) and its aspects to natal points (month-scale triggers); the progressed
  Sun changing sign (~30 years); progressed lunation phase (`progressed_lunation`). Note:
  `forecast()` does **not** compute progressed planet stations (retrograde/direct turns)
  or progressed angles.
- **Solar arc**: everything moves by the Sun's arc (~1°/year). `forecast()` computes hard
  aspects (conjunction, square, opposition) of solar-arc planets to natal angles,
  luminaries, and the chart ruler (1° ≈ 1 year).
- **Primary directions** (not computed by `horoskopos` / `forecast()`): the classical
  event-timing method (diurnal rotation, Ptolemy's key 1° = 1 year or Naibod). Powerful
  but highly sensitive to birth time: a 4-minute error shifts timings by about a year.
  Never invent primary-direction dates; note that dedicated calculation and verified
  birth time are required.

## 9. Eclipses

- An eclipse within ~3° of a natal luminary, angle, chart ruler or lord of the year
  (conjunction or opposition; ~1.5° for squares) signals a turning point in that topic over
  the following months. The forecast lists contacts and the natal house.
- Eclipses repeat in families (Saros) and near the nodes; a natal chart born near an
  eclipse (`lunation.prenatal_eclipse_hint`) is sensitive to those degrees.

## 9b. Lunations (new and full moons)

Library: `horoskopos.lunations.lunations(subject, start, end, location=...)`, also merged into
`forecast()` as the "lunations" technique (eclipses stay under "eclipses").

- **New moon** = a seed: the natal house of its degree is where something starts or
  refocuses for the coming month. **Full moon** = culmination and visibility: read the
  **axis** (Moon's natal house vs Sun's natal house) as two areas pulled into tension and
  brought to a head; whatever was started near the previous new moon in that zone shows.
- **Weight comes from contacts.** A lunation that touches nothing personal is background
  weather. One within ~3° of a natal luminary, angle, chart ruler, lot, or the lord of the
  year is a monthly trigger (the fact list gives orbs). Eclipses are lunations near the
  nodes and last for months rather than weeks.
- **The lunation chart** (cast for where the person is): its rising sign and angular
  planets colour the month; the **lunation ruler** (domicile lord of the Moon's sign) and its
  natal house/condition say where the effect is carried.
- **Time-lord links** multiply relevance: the lunation touches an active time lord, falls in
  the profected month sign, or its ruler is a time lord.
- **Lunar phase return**: each month, when the Sun–Moon angle repeats the natal one, some
  astrologers mark a personal monthly reset. Minor; mention only if asked (`phase_returns=True`).
- **Progressed lunation cycle** (Rudhyar, `progressed_lunation`): the secondary-progressed
  Sun–Moon phase describes a ~29.5-year arc: progressed new moon = a new life cycle seeds
  (often felt as an ending + quiet start), first quarter = crisis in action (~7 years in),
  progressed full moon = fulfilment, visibility, relationships mirror you (~15 years in),
  last quarter = reorientation, balsamic = release before the next seed. Use as life-chapter
  background, never as an event prediction.
- Phrase lunations as weeks of emphasis ("around the full moon of 20 February"), never as
  single-day events.

## 10. "This year" recipe (what to write)

1. State the profection: year house topic + lord of the year + its natal condition.
2. State the selected timing mode. For Hellenistic-focused work, report profections and
   ZR Spirit/Fortune L1/L2 (including peaks and loosing of the bond); add firdaria only as Persian/medieval hybrid.
3. Solar return summary (with location stated).
4. Slow transits and eclipses touching the lord of the year, angles, luminaries, chart ruler;
   multi-pass stories.
5. Progressed Moon sign/house and key progressed aspects; solar-arc hits; progressed
   lunation phase as chapter background.
6. The top 2–3 convergence windows from `clusters()`; for each, list the techniques and
   topics. Distinguish independent time-lord activations from transit triggers and multiple
   outputs that may share the same underlying calculation.
7. One or two "background" themes (long transits, ingresses).
8. Keep it to themes and windows, with dates as windows ("mid-June to early August"),
   not single-day promises. Exact dates are for the technical appendix.

## 11. Timing honesty

- Timing claims are the most testable part of astrology; phrase them as windows of
  emphasis, never as guaranteed events.
- Always state birth-time sensitivity: profections, returns' houses, ZR (via Fortune/Spirit
  which depend on the ASC) and primary directions all depend on it; transits to planets do not depend on birth time.


## 12. Timing synthesis

A forecast must separate three layers:

1. **Natal promise / capacity:** what the natal chart signifies for the topic. Timing
   techniques do not create a topic from nothing.
2. **Time-lord activation:** which natal topics are brought forward by profections, zodiacal
   releasing, firdaria or another declared time-lord system. State which tradition each
   technique belongs to.
3. **Trigger / circumstance:** transits, stations, eclipses, lunations or returns that may
   coincide with or sharpen an already activated topic. A trigger alone is not a prediction.

For each proposed window, state the natal topic involved, the activating time lord and its
condition, the trigger present, and any contrary evidence. If there is no clear natal topic
or activation, describe the transit as background weather rather than a major life event.

Do not call a cluster "independent convergence" if several entries are generated by the
same underlying transit or time lord. Explain dependencies. Do not invent cluster scores,
probabilities or event descriptions not present in the forecast data.

## 13. Traditional versus hybrid forecast declaration

Every timing report must declare one of these modes:

- **Hellenistic-focused:** profections, zodiacal releasing and relevant traditional natal
  testimonies; include only other techniques if explicitly requested and historically
  labelled.
- **Traditional hybrid:** Hellenistic methods combined with Persian/medieval firdaria or
  other later techniques, with provenance stated.
- **Modern hybrid:** traditional timing combined with modern outer-planet transits,
  secondary progressions, solar arcs, Chiron or other modern techniques.

Never describe all three as one undifferentiated "traditional timing system."
