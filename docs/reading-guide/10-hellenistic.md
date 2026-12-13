# 10 · Hellenistic module

Use with `00-core.md` and `01-significations.md`. Sources of the doctrine: Dorotheus,
Valens, Ptolemy, Paulus, Rhetorius, Antiochus/Porphyry (paraphrased; modern
reconstructions by Brennan, Schmidt, Dykes and others).

## 1. Foundations

- **Whole-sign houses.** The rising sign is the 1st house; each next sign is the next house.
  Use fact sheet `placements[*].house` (whole-sign) for topics. Retain the MC/IC and quadrant
  angles as a separate layer of angular prominence; do not describe quadrant houses as simply
  a later or irrelevant invention. See `13-aspects-and-configurations.md` and
  `14-houses-and-topics.md` for historical and interpretive nuance.
- **Seven planets.** Outer planets are not part of this frame. Nodes are used as points.
- **Sign-based aspects.** Planets "see" each other when their signs are sextile, square,
  trine, opposite or co-present. Degree closeness and application/separation are separate modifiers. Use `aspects_by_sign`
  as the default configuration layer. Preserve out-of-sign degree contacts as separately
  labelled secondary data when supplied; do not silently treat them as ordinary sign-based
  configurations or claim they are universally meaningless.
- **Aversion** (`aversions`): signs 1, 5, 7 or 11 apart share no ray. Planets in aversion
  cannot help or harm each other directly; a house lord averse to its house manages it
  "blind"; planets averse to the ASC (in 2, 6, 8, 12) act outside the native's control.

## 2. Sect (do this first)

- Day chart: Sun above the horizon. Sect light Sun; benefic of sect Jupiter; malefic of sect Saturn.
- Night chart: sect light Moon; benefic of sect Venus; malefic of sect Mars.
- The benefic of sect is generally the more constructive benefic; the malefic contrary to
  sect is generally the more difficult malefic. These are major modifiers, not absolute
  verdicts: assess each planet's dignity, place, configurations and role in the question.
- The sect light is a major organiser of the chart's sect condition. Its condition is
  important, but is not a single measure of whether a life is “supported.”
- Mercury takes sect from orientality (oriental = diurnal, occidental = nocturnal).
- Halb (planet in its sect's hemisphere) and hayz (halb + in a sign of its gender) are
  extra "comfort" conditions; minor, use as tie-breakers.

Interpretive keys: a dignified malefic of sect gives disciplined strength; a debilitated
malefic contrary to sect, angular and overcoming the lights, is the chart's chief difficulty.

## 3. Planet condition (Hellenistic emphasis)

From the fact sheet: `dignities`, `solar_phase`, `placements` (angularity, joy, averse),
`testimonies`, `enclosures`, `receptions`.

- **Domicile lord as host.** A planet in another's sign is a guest; its welfare depends on
  the host's condition and whether host and guest see each other.
- **Solar phase.** Use the computed phase label and exact elongation. Under the beams,
  combustion and cazimi are distinct conditions; thresholds vary by source and implementation.
  Do not treat any numerical threshold in the software as universal ancient consensus.
  Visibility can modify availability and prominence; it does not mechanically erase a planet.
- **Bonification / maltreatment** (`testimonies`, under the package convention): read the
  actual giver, receiver, configuration and sect. Do not apply an undocumented universal
  orb or turn a testimony into an unconditional promise. A planet can receive support and
  pressure simultaneously; describe both.
- **Overcoming** (`aspects_by_sign[*].overcoming`): the planet in the 10th sign from another
  dominates it. A benefic overcoming = protective upper hand; a malefic overcoming =
  pressure, control, limitation over the overcome planet's topics.
- **Joys**: a planet in its joy is in a place traditionally aligned with its nature; this is
  a specific reinforcement, not a guarantee that the house topic is pleasant.
- **Reception**: state which planet receives which and by what dignity. In the stricter
  common usage, reception involves a configuration; variants exist. Reception can mitigate
  or support but does not guarantee help. Mutual reception without configuration is an
  indirect bond in some traditions, not equivalent to an operative aspect.

For detailed condition analysis, load `12-planetary-condition.md`; for configuration and
aspect nuance, load `13-aspects-and-configurations.md`.

## 4. The chart ruler and the topics

1. **Chart ruler** = lord of the rising sign. Its house = where life's direction is pulled.
   Its condition = how capable the native feels steering life.
2. **For each topic** (house): sign → occupants → lord (condition, placement, aspect to its
   house) → aspects to the house sign → natural significator → relevant lot.
3. **Triplicity lords** of the sect light (Dorotheus): the three lords of the element the
   sect light is in describe life in three phases (early, middle, late) and general support.
   First lord = sect-lord of that triplicity, second = the other, third = participating.
   Read their angularity and condition; the facts list `triplicity_lords` per planet.

For topic selection and the distinction between whole-sign places and quadrant angles,
load `14-houses-and-topics.md`.

## 5. Lots in practice

Lots are topical places, not planets or standalone verdicts. The package's seven-Lot
calculation follows the Paulus Alexandrinus formula family with day/night reversal; do not
assume that every historical author used the same formulas. In particular, Valens and
Firmicus give different Eros/Necessity formulas. State the formula tradition before
interpreting a Lot.

For each relevant Lot, read its sign and whole-sign place, domicile ruler and the ruler's
condition, occupants, sign configurations and exact degree contacts (as separate layers),
then connect it to the primary house/rulers for the user's question. The ruler is the Lot's
steward; the planet associated with the formula is a conceptual significator, not a
replacement for the ruler. Do not double-count it.

- **Fortune**: body and circumstances; material conditions, not a luck or wealth score.
- **Spirit / Daimon**: intentional mind, character, choice, action and vocation; not simply
  a modern psychological "soul".
- **Eros**: desire, affection, friendship and voluntary association; not only sex or marriage.
- **Necessity**: constraints, compulsion, obligations and adversarial conditions; not doom.
- **Courage**: daring, initiative and action under risk; not automatically virtuous bravery.
- **Victory**: advantage, favourable outcomes, reward, confidence and supportive association;
  not guaranteed fame or success.
- **Nemesis**: limits, correction, accountability and exposure; never use as a death or doom
  indicator.

Fortune's 11th derived place can describe acquisition/gains in a named traditional method,
but it is not a guaranteed income indicator and its planets are not automatically "money
planets". Zodiacal releasing from Fortune and Spirit should remain distinct. Do not extend
releasing to the other five Lots without explicit source/method support.

For the full formula table, source history, individual interpretive protocols and derived
places, load `15-lots-and-derived-places.md`. When the user's question is specifically
about Lots, this module is required, not optional.

## 6. Hellenistic topic recipes

- **Character / mind**: Mercury and the Moon (Ptolemy), the ASC and its lord, planets in
  the 1st. Mercury's condition = quality of reasoning and speech; the Moon = temperament,
  emotional responses; the ASC lord = drive and orientation.
- **Livelihood & money**: 2nd house and its lord; Fortune and its lord; 11th from Fortune;
  Jupiter (abundance) and Saturn (scarcity/lasting assets).
- **Career & action**: 10th sign and its lord; planets on the MC degree; Spirit and its lord;
  the "praxis" significators Mercury, Venus, Mars (after Ptolemy, simplified: the one most
  connected to the Sun, Moon and MC by aspect or rulership shapes the kind of work: Mercury = intellect, writing,
  trade; Venus = arts, beauty, pleasure trades; Mars = force, tools, competition, medicine/surgery).
- **Marriage / partnership**: 7th sign and lord; Venus, Mars, Eros and relevant lunar
  testimony. Some historical authors use gender-specific significators; if discussed, label
  the source and historical convention. The package default should not impose gendered
  assumptions on the native.
- **Children**: 5th sign and lord, Jupiter, Venus. Do not predict fertility or number of children.
- **Siblings**: 3rd sign and lord; natural significator varies by author (Mars in several
  traditional sources, Mercury in others).
- **Parents**: 4th/10th places and rulers; natural significators vary by author and sect.
  Name the chosen doctrine rather than treating one assignment as universal.
- **Travel / foreign**: 9th and 3rd, the Moon, planets in the 9th; lord of the 1st in the 9th.
- **Friends / allies**: 11th sign and lord, Jupiter.
- **Hidden adversity / retreat**: 12th sign and lord, Saturn's condition.

For a more precise distinction between livelihood, vocation, work, public standing and gains,
load `16-vocation-and-livelihood.md`.

## 7. Time lords (detailed in `40-timing.md`)

The traditional timing layer supplies annual profections, zodiacal releasing from Fortune
and Spirit, and Dorothean triplicity-lord periods. Firdaria is a Persian/medieval technique,
not Hellenistic; it may be used in a clearly labelled hybrid traditional forecast. See
`40-timing.md` for method boundaries and synthesis.
Activated topic = the period sign's house + the period lord's natal condition.

For evidence weighting, source attribution and conflict resolution, load
`17-doctrinal-provenance.md` and `18-interpretive-synthesis.md`.

## 8. Common errors to avoid

- Treating sign-based configuration, degree proximity and application as the same thing.
- Silently replacing whole-sign places with quadrant houses, or ignoring angular degrees.
- Treating a peregrine planet as "bad": it is a guest; look to its host.
- Ignoring sect: Mars in a night chart is not the same Mars as in a day chart.
- Reading the 6th/8th/12th only as illness, death and enemies; use the planets and signs
  involved and the derived-house meanings.
