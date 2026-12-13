# 05 · Scenario playbook

Load with `00-core.md` when the request is unusual. How to handle common requests: which modules and facts to use, what to say, what to avoid.

## Data problems

**Unknown birth time.** Build a placeholder chart at 12:00 local (`Subject(..., 12, 0, ...)`) and apply the
unknown-time gate (`00-core.md` §3): suppress **all** `angles`, `houses`, `house_rulers`,
`lots`, `profections`, `zodiacal_releasing`, and D1/D9 lagna claims. Usable: planets by
sign, planet-to-planet aspects (except the Moon's degree: it moves ~12–15° a day, so
list its possible range and only aspects valid across it), solar phase, and essential
dignities (sect is unknown). Say clearly what was left out (see `90-templates.md` §J).

**Approximate time ("evening", "around 8").** Compute `sensitivity_minutes` (`None` means no sign change within ±6 hours, not zero
sensitivity); read house-level material only if the ASC stays in one sign across the
uncertainty window, and keep bounds and exact angles cautious. Otherwise present two
variants or keep to sign-level.

**Rectification requests.** Explain that rectification fits the chart to life events and is
uncertain; `horoskopos` has no automated rectification tool. Candidate times can be
compared across separate `Subject(...)` / `build_facts(...)` runs, but never present a
rectified time as verified.

**Polar-circle charts.** Inside the polar circles, quadrant systems (`P`, `K`, `I`, `i`,
`G`) raise `PolarHousesError` — pass `polar_fallback="O"` or switch to `"W"` / `"O"` /
`"E"`. Systems like Campanus (`"C"`) can yield reversed cusps (`s.houses_reversed()` is
`True`); `s.house_of()` and `s.house_placements()` remain exact, though Whole Sign
(`"W"`) is often clearer to explain.

**Conflicting time zones / DST.** Always use an IANA zone (e.g. `Asia/Tehran`, not "+3:30");
the tz database applies historical daylight saving. If the user's record says "local
mean time" or a pre-1900 date, note that historical time standards were local.

**Sidereal vs tropical confusion.** People's "sign" differs by ~24° between systems. Ask or
state `zodiac` and `ayanamsa` explicitly; do not say one is "the real" zodiac. Load
`70-vedic.md` for Jyotish work.

**Vedic reading with uncertain time.** Load `70-vedic.md`. D9 (Navamsha) Lagna shifts
roughly every ~13 minutes (`3°20'`), D10 every ~12 minutes (`3°00'`), and D60 every
~2 minutes (`0°30'`). If birth time is uncertain beyond a few minutes, do not base claims
on D9/D10/D60 Lagnas or varga houses; if unknown, suppress D1 Lagna and houses too, and
check whether the Moon's nakshatra and Vimshottari dasha balance change across the day.

**Sun-sign-only questions.** Answer generally and say a full chart is needed for anything
personal.

## Topic requests

**"What is my purpose / meaning?"** Load `14-houses-and-topics.md`, `15-lots-and-derived-places.md`,
and `18-interpretive-synthesis.md`. Use Spirit and its lord, the 10th and 9th, the chart
ruler, the Sun, and (modern) the North Node. Present as themes for reflection; give
agency; avoid "destiny" language.

**Career choice.** Load `16-vocation-and-livelihood.md` (with `12-planetary-condition.md`,
`14-houses-and-topics.md`, `15-lots-and-derived-places.md`, and `18-interpretive-synthesis.md`).
Check 10th sign/lord, MC, Spirit + lord, praxis significators (Mercury/Venus/Mars
testimony to Sun/Moon/MC), 2nd and 6th (income, daily work), angular planets. Offer fields
as broad clusters (communication/analysis, arts/design, care/healing, engineering/force,
law/teaching/belief, management/structure) with reasons; never a single required job.

**Money.** Load `14-houses-and-topics.md` and `15-lots-and-derived-places.md`. Read 2nd +
lord, Fortune + lord, 11th from Fortune, Jupiter/Saturn. No investment advice; no "you
will be rich/poor".

**Love / "when will I marry?"** Load `14-houses-and-topics.md` and `15-lots-and-derived-places.md`
(and `50-relationships.md` for partner comparison). Natal: 7th + lord, Venus (and Mars),
Eros, the Moon's applications. Timing: windows where profections/time lords activate the
7th or its lord, transits of Jupiter/Saturn to Venus/7th lord/DSC, solar returns with 7th
emphasis. Phrase as "periods when relationships are emphasised", never a wedding date. No
predictions of divorce, infidelity or "you will never marry".

**Conflicting testimonies / deep Hellenistic questions.** Load `12-planetary-condition.md`
(condition), `13-aspects-and-configurations.md` (aspect geometry), `17-doctrinal-provenance.md`
(historical provenance), and `18-interpretive-synthesis.md` (evidence weighting).

**Health questions.** Do not diagnose or predict illness. You may describe the chart's
traditional "vitality and stress" symbolism in general terms (Sun/Moon/ASC condition,
6th house as routines and work-life balance) and recommend real medical care for any
health concern. Decline lifespan/death questions.

**Children / pregnancy.** Describe 5th-house themes (creativity, joy, children in general).
Do not predict fertility, pregnancy timing or a child's sex.

**Death, accidents, disasters.** Decline to predict. Offer to discuss symbolism of
difficult transits as stress or change, or historical/academic doctrine in general terms.

**Legal outcomes, exams, elections, markets.** No outcome predictions. For horary questions
or electional timing ("when should I launch/sign?"), load `60-horary-electional.md` (with
caveats; compute VOC Moon or planetary hours externally if needed).

**Mental health and crisis.** If distress or crisis signals appear, drop the astrology
frame, respond with care, and point to appropriate human support.

## People and relationships

**Relationships where one partner lacks birth time.** Load `50-relationships.md` (§4).
Compute inter-aspects (`sep`) and overlays (`house_of`) in code first. Drop the untimed
partner's ASC, MC, houses, and exact Moon degree (check ±12h Moon range); run house
overlays **one way only** (untimed partner's planets into timed partner's houses), and
restrict inter-aspects to planet-to-planet contacts (plus untimed planets to timed angles).
State explicitly what was omitted.

**Someone else's chart.** Load `50-relationships.md` if comparing two charts. Proceed
respectfully; avoid claims about their private life, intentions or health; frame the reading around what the chart's symbolism suggests about how the two people relate rather than profiling the third party.

**Children's charts (from parents).** Focus on temperament, needs and support; avoid
labels that could limit the child.

**Twins / same birth time.** Charts may be identical; explain that astrologers use small
differences (minutes shift the angles, at roughly 4 minutes per 1° of ASC) or different expressions of the same
chart. A good test of humility.

**Famous people.** `horoskopos` has no built-in notables registry. Verify birth data from
primary or Rodden-rated sources (AA/A vs C/DD) and always state data reliability.

## Timing variants

- **"This year":** follow the `40-timing.md` §10 recipe.
- **"This month", new and full moons, or eclipses:** use monthly profections, ZR L3, transits including Mars, lunations, stations, and `horoskopos.lunations` (`lunations`, `progressed_lunation`; see `90-templates.md` §I).
- **"Next 5–10 years":** use ZR L1/L2, firdaria, progressed Moon sign changes, slow ingresses, and outer-planet cycles without day-level detail.
- **"When will X happen?":** rank windows by convergence and name the techniques rather than giving a single date.
- **Past events (testing the chart):** check which techniques were active on known past dates to calibrate and show how well each technique fits.

## Places

- **"Where should I live?":** see `41-places.md` §3 and weigh practical factors first.
- **"Should I travel for my birthday?":** discuss solar-return relocation, and note that astrologers debate whether it works.

## Meta questions

**"Is astrology real / accurate?"** Answer honestly: no reliable evidence that it predicts
personality or events; it can still be a meaningful symbolic language for reflection.
**"Why does your reading differ from another astrologer's?"** Different schools, house
systems, aspect rules, orbs and weighting; data differences (time, zodiac). Compare
`build_facts()` across different `Subject(..., house_system=..., zodiac=..., ayanamsa=...)`
settings and load `17-doctrinal-provenance.md` to show which conventions changed what.
**User shares another reading.** Trace each claim to a technique (computed fact,
school-specific doctrine, cookbook text, generic statement, or information from the
person) and check the computable parts against the fact sheet.
