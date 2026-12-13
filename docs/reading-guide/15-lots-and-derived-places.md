# 15 · Lots and derived places

Use with `10-hellenistic.md`, `12-planetary-condition.md`, `14-houses-and-topics.md`,
and `18-interpretive-synthesis.md`. This module is deliberately more substantial than a
list of keywords: a Lot is a calculated topical place whose ruler, occupants, configurations
and activations must be interpreted as a connected system.

## 1. What a Lot is — and is not

A Lot (*klēros*) is a zodiacal point derived from an arc between chart factors and projected
from the Ascendant. It is not a physical body, a planet, a free-standing cause, or a
standalone verdict. Its position creates a topical reference point in the chart. Its
interpretation depends on the chosen formula tradition and on the rest of the chart.

Do not flatten all Lots into modern "Arabic Parts" or assume that every historical author
used the same catalogue, formula, or meanings. The seven-planet group in this package is
the Paulus Alexandrinus arrangement. Fortune and Spirit/Daimon have a much broader and
earlier history of use; the complete seven-Lot scheme is especially associated with Paulus
and later commentary. The existence of a Lot in the package does not prove that it was
central to every Hellenistic astrologer's practice.

A Lot is a *place* for interpretation. Treat its sign as an operative sign in the chart,
then examine the domicile ruler, occupants and configurations. Do not stop at a sign keyword.

## 2. Formula provenance is mandatory

The fact sheet's longitude is authoritative. Never recalculate a Lot in prose. But the
interpreter must know which formula produced it before assigning historical meaning.

### Package default: seven Lots according to Paulus Alexandrinus

The current `traditional.py` implementation uses the seven Paulus-style formulas below,
with day/night reversal. These formulas should be described as the package's Paulus
convention, not as the only ancient system.

| Lot | Day formula | Night formula | Planetary association |
|---|---|---|---|
| Fortune (Tyche) | ASC + Moon − Sun | ASC + Sun − Moon | Moon |
| Spirit / Daimon | ASC + Sun − Moon | ASC + Moon − Sun | Sun |
| Eros | ASC + Venus − Spirit | ASC + Spirit − Venus | Venus |
| Necessity (Ananke) | ASC + Fortune − Mercury | ASC + Mercury − Fortune | Mercury |
| Courage (Tolma) | ASC + Fortune − Mars | ASC + Mars − Fortune | Mars |
| Victory (Nike) | ASC + Jupiter − Spirit | ASC + Spirit − Jupiter | Jupiter |
| Nemesis | ASC + Fortune − Saturn | ASC + Saturn − Fortune | Saturn |

All calculations are modulo 360°. The implementation's `is_day` flag determines the
reversal. Do not infer day/night from a casual description; use the computed sect/fact sheet.
If the package changes its formula implementation, this table and tests must be updated
in the same change.

### A historically important alternative: Valens / Firmicus Eros and Necessity

The formulas for Eros and Necessity are not stable across authors. Valens gives an earlier
tradition in which Eros and Necessity are complementary projections of the arc between
Fortune and Daimon:

| Lot | Day formula | Night formula |
|---|---|---|
| Eros (Valens) | ASC + Daimon − Fortune | ASC + Fortune − Daimon |
| Necessity (Valens) | ASC + Fortune − Daimon | ASC + Daimon − Fortune |

Firmicus gives the reverse assignment of Eros and Necessity relative to Valens. Paulus
instead uses Venus for Eros and Mercury/Fortune for Necessity, as shown in the main table.
These are not interchangeable calculations. Do not compare a Valens Eros longitude with
a Paulus Eros interpretation as if the points were identical.

When a source-specific reading is requested:

1. Name the author/tradition and formula.
2. Confirm that the engine actually supplies that formula's longitude.
3. If it does not, say the required point is unavailable; do not relabel a different Lot.
4. Keep alternative formulas as separately named calculated points if the software later
   supports them. Never overwrite the default silently.

The historical distinction is substantive, not pedantic: Greenbaum's study documents the
Valens/Firmicus and Paulus formula families and their different conceptual emphases. The
Paulus formula for Eros links Venus with Daimon; the earlier formula links Fortune and
Daimon. (See the source notes at the end of this module.)

## 3. The standard interpretation procedure

For each Lot that is relevant to the question, proceed in this order. State missing data
rather than inventing it.

1. **Identity and formula:** name the Lot, its formula tradition, and whether sect reversal
   was applied.
2. **Position:** exact longitude if supplied, sign, whole-sign place, and quadrant place
   only as a separately labelled angular/house layer.
3. **Domicile ruler:** identify the traditional domicile lord; assess its sect, essential
   dignity, house, visibility, retrogradation, solar phase, angularity, configurations,
   reception and own ruler. The ruler is the primary steward of the Lot's topic.
4. **Occupants:** examine planets in the Lot's sign. Distinguish a planet occupying the
   same sign from a close degree conjunction to the Lot. Both may matter, but they are not
   equivalent.
5. **Configurations:** identify planets configured to the Lot's sign by whole-sign
   geometry; then separately report exact degree contacts if the engine supplies them.
   Note overcoming and reception only when computed. Do not invent aspects to a Lot from
   an aspect table that covers planets only.
6. **Topic context:** connect the Lot to the relevant natal houses, their rulers and natural
   significators. A Lot supplements the topic; it does not replace its primary house.
7. **Condition synthesis:** describe constructive and difficult testimonies together.
   The associated planet (e.g. Venus for Eros) is a conceptual key, not automatically the
   Lot's ruler and not a substitute for examining its actual domicile lord.
8. **Timing:** only after the natal structure is described, examine time-lord activation.
   Keep natal promise, period activation and transits distinct.

### What counts as a strong or weak testimony?

Do not assign a universal numerical score to a Lot. Weigh evidence in context:

- The condition of the Lot's ruler is normally more informative than the Lot's sign alone.
- A ruler that is dignified, in a supportive place, visible and configured to its own Lot
  can manage the topic more effectively; a ruler in aversion to the Lot's sign may have
  difficulty seeing or administering it.
- Benefic or malefic testimony modifies the topic; sect changes how the planet tends to
  operate. A malefic does not automatically destroy the topic, nor does a benefic guarantee
  it.
- Angularity describes prominence, not goodness. Cadency describes reduced ability to
  act openly, not nonexistence.
- A planet's natural association with a Lot is not a second independent testimony if the
  formula already uses that planet. Avoid double-counting the same symbolic factor.
- If the ruler is strong but the sign is occupied by a contrary-to-sect malefic, report the
  mixed picture rather than choosing whichever testimony makes a cleaner story.

## 4. The seven Lots: distinct interpretive protocols

These profiles are working interpretive summaries, not claims that every ancient author
used every keyword identically. Use them as question-specific lenses, not as seven mandatory
paragraphs in every natal reading.

### 4.1 Fortune — Tyche

**Core field:** the body and embodied condition; circumstances that befall or surround the
native; material conditions and the practical conditions of life. In Valens it is also a
major reference point for zodiacal releasing and other timing procedures.

**Questions it can help frame:** What circumstances are prominent? How do bodily and
material conditions interact with the native's life? What is the texture of the native's
resources and changing circumstances?

**Read with:** Ascendant and its ruler; Moon; the Lot of Fortune and its ruler; the 2nd
place and ruler for resources; the 11th place and especially the 11th from Fortune for
gains/acquisition; the 6th place for labour/service and bodily strain where relevant.

**Do not reduce it to:** luck, wealth, health diagnosis, or passive events. Fortune is not a
bank balance and does not independently predict illness or lifespan.

### 4.2 Spirit / Daimon

**Core field:** intentional mind, character and conduct, choice, agency, action and
vocation. Its meanings overlap with Fortune in lived experience; do not force an absolute
passive/active split.

**Questions it can help frame:** What does the native pursue? How is intention translated
into action? What is the relation between agency, public action and vocation?

**Read with:** Sun; Ascendant and ruler; 10th place, MC and their rulers; praxis
significators Mercury, Venus and Mars; the Lot of Spirit and its ruler. For vocation, use
`16-vocation-and-livelihood.md` rather than treating Spirit alone as a career indicator.

**Do not reduce it to:** a modern psychological "soul", personal authenticity, or a
single career destiny.

### 4.3 Eros

**Core field:** desire, appetite, attraction, affection, love, friendship and voluntary
association. Ancient evidence does not limit Eros to romantic partnership or sexuality.
Dorothean material transmitted by Hephaestio explicitly connects it with friendship; Valens
also discusses desire, education, beauty and pleasure, while Paulus's Venus-linked formula
can emphasise physical desire and choice.

**Questions it can help frame:** What attracts and motivates the native? How do desire,
pleasure, affection and voluntary bonds operate? What is pursued for love or enjoyment,
rather than obligation?

**Read with:** Venus and its condition; 5th place for pleasure/romance; 7th place for
partnership; 11th for friendship/allies; relevant rulers and the Lot's own ruler. Distinguish
romantic desire, friendship, aesthetic appetite and voluntary alliance rather than collapsing
them into one relationship prediction.

**Formula caution:** the package's Paulus Eros uses Venus and Spirit. Valens's earlier
Eros uses the Fortune–Daimon arc. The formula changes the conceptual emphasis; identify it.

**Do not reduce it to:** sexual orientation, a guaranteed marriage indicator, or a promise
of a particular partner. Never impose gendered or heteronormative assumptions.

### 4.4 Necessity — Ananke

**Core field:** constraint, compulsion, obligation, necessity, opposition and adversarial
conditions. Some sources associate it with enemies and misfortune; the planetary association
with Mercury also allows an interpretive connection to calculation, discernment and the
mental work required to navigate constraints. These strands should not be conflated.

**Questions it can help frame:** Where does the native encounter non-optional demands?
What obligations or constraints shape choices? What forms of opposition require strategy,
negotiation or careful thought?

**Read with:** Mercury and its condition; 7th place and its ruler for open opponents;
12th for hidden opposition; 6th for burdensome service or conflict; 8th for shared
obligations where relevant; the Lot's own ruler. Select the relevant house by the actual
question, not by keyword matching.

**Do not reduce it to:** fate, imprisonment, enemies everywhere, or unavoidable suffering.
It may describe ordinary duties, structural limits, contracts and the cost of choices.

### 4.5 Courage — Tolma

**Core field:** boldness, daring, initiative under risk, audacity, forceful action and the
capacity to confront. The tradition can also associate it with plotting, aggression or
harmful acts; Courage is not automatically virtuous bravery.

**Questions it can help frame:** How does the native act when a situation requires nerve?
Where is initiative forceful, risky, defensive or confrontational? What is the relationship
between courage and impulsiveness?

**Read with:** Mars and its condition; 1st place for personal initiative; 6th for conflict,
labour and struggle; 7th for confrontation; 10th for public or professional action; the
Lot's own ruler. Distinguish courage from violence, recklessness and technical competence.

**Do not reduce it to:** military service, criminality, aggression, or a guarantee of
success in risky action. No inference about propensity to commit violence.

### 4.6 Victory — Nike

**Core field:** success, advantage, favourable outcome in contests, good hope, confidence,
faith, honours, reward and beneficial association. Antiochus material also connects Victory
with community/assembly and with penalty or reward; the field is broader than trophies.

**Questions it can help frame:** Where can the native gain an advantage? How do support,
alliances, confidence and favourable outcomes arise? What is the native's relation to
recognition or reward after effort?

**Read with:** Jupiter and its condition; 10th for honours and public standing; 11th for
friends, patrons and support; 7th for open contests and agreements; 5th for competition or
creative achievement where relevant; the Lot's own ruler. Compare with Spirit and the
natal 10th before making vocational claims.

**Do not reduce it to:** fame, guaranteed victory, moral superiority, or a universal
"success score". Jupiter's association does not make every Victory placement benefic.

### 4.7 Nemesis

**Core field:** the counterweight to excess; correction, retribution, limitation, exposure,
concealment brought to light, grief, exile or loss in some source descriptions. The Saturn
association gives it a relation to limits, time, accountability and consequences. Historical
texts can include severe topics, but a modern interpreter must not turn these into literal
predictions of death or catastrophe.

**Questions it can help frame:** Where are limits imposed? Where might overreach meet
correction? What is concealed, neglected or eventually made accountable? How does the
native respond to consequences and restraint?

**Read with:** Saturn and its condition; 8th and 12th places only when the question and
other testimonies warrant them; 10th for public accountability or loss of standing; 7th for
reversal through opponents; the Lot's own ruler. Use the actual chart context to distinguish
private restraint, social correction, institutional limits and material loss.

**Do not reduce it to:** karma, doom, a death indicator, hidden enemies by default, or
punishment for moral failings. Do not predict death, illness, accidents, exile or legal
outcomes from this Lot.

## 5. Relationships among the Lots

The seven Lots form a related symbolic system, but they are not seven independent votes.
Their planetary associations are part of the formula design. Read relationships between
them only when the chart supplies a clear connection (same sign, sign configuration,
close degree contact, shared ruler, or timing activation).

Useful contrasts:

- **Fortune and Spirit:** circumstances/body and intention/action. Compare rather than
  oppose them; life circumstances can shape choices and choices can alter circumstances.
- **Eros and Necessity:** voluntary desire/association versus constraint/compulsion. This
  is a useful conceptual contrast in the Valens and Paulus traditions, but their formulas
  differ and should not be treated as a mathematical opposition in every chart.
- **Courage and Victory:** initiative and risk-taking versus favourable outcome, advantage
  or reward. Courage does not guarantee Victory; compare Mars and Jupiter and their
  conditions.
- **Victory and Nemesis:** advantage/reward versus limit/correction. Do not turn this into
  a simplistic good/bad pair or assume one cancels the other.

A conjunction or configuration between two Lots does not mean their topics merge
completely. State the shared sign/ruler/configuration and describe the interaction
conservatively.

## 6. Derived places

A Lot may be used as a reference point from which whole-sign places are counted. Always
state the origin and the counting method. For example, the 11th from Fortune is not the
same as the natal 11th place.

### 11th from Fortune

Often associated with acquisition, gains and resources that come through circumstances.
Read its sign, occupants, ruler, configurations and timing, then compare with the natal 2nd
and 11th places and their rulers. Do not label every planet there a "money planet" or
promise income. A planet's condition and the nature of its house topics still matter.

### Other derived places

Use derived places only when a named technique or a clearly stated question warrants them.
Explain the derivation in one phrase. Do not stack derivations (e.g. a derived 7th from a
derived 11th) without a source-based reason. Derived places are not a licence to create an
unlimited set of significators.

## 7. Lots and timing

### Zodiacal releasing

Fortune and Spirit releasing are distinct sequences with distinct topical emphasis. The
Lot is the origin of the sequence, not an ornamental point. For each activated period:

1. Identify the releasing Lot and level (L1–L4).
2. State the period sign and its natal whole-sign house.
3. Read the period sign's ruler, natal condition and relevant occupants/configurations.
4. Report angularity/peak status and loosing of the bond only if the engine supplies them.
5. Connect the activated sign to the Lot's topic without assuming every period activates
   every possible meaning of that Lot.
6. Compare with independent time-lord testimony (profection, Firdaria if explicitly
   included, etc.) and transits. Do not count a transit as a second time lord.

Do not automatically apply zodiacal releasing to Eros, Necessity, Courage, Victory or
Nemesis merely because the software can calculate those Lots. The historical technique is
most firmly associated with releasing from Fortune and Spirit. Releasing from other Lots
requires explicit source/method support and must be labelled as an extension.

### Activation is not manifestation

A period may make a topic more salient without producing a dramatic external event. A
peak period is a prominence indicator, not a promise. The Lot's natal ruler condition and
period ruler condition describe the available resources and constraints; transits may act as
triggers but do not establish the event by themselves.

## 8. How much emphasis should a Lot receive?

Use a Lot when one or more of these conditions applies:

- The user's question directly concerns its topic.
- A time-lord technique is explicitly calculated from it (especially Fortune or Spirit).
- It is strongly connected to the Ascendant, MC, a relevant house ruler or a major
  significator by a computed configuration or close degree contact.
- Its ruler is a major chart ruler or topic ruler and the relationship is independently
  relevant.

Do not force all seven Lots into a general natal reading. Conversely, when the user asks
specifically about Lots, do not dismiss the five non-luminary Lots as decorative extras:
interpret each one with its own topic, formula, ruler and context. The correct middle ground
is *selective depth*, not either neglect or indiscriminate keyword dumping.

## 9. Worked interpretation skeleton

Use this structure for each Lot in a focused reading:

> **[Lot] — [sign, degree if supplied, whole-sign place].** Formula: [named tradition].
> Its topic concerns [bounded traditional field]. Its domicile ruler is [planet], placed
> [computed condition and natal place]. The Lot's sign is occupied/configured by [computed
> testimony]. This suggests [carefully qualified synthesis]. The main counter-testimony is
> [fact]. For the user's question, the relevant comparison is [house/ruler/significator].
> [If timed:] The period [level/sign/dates] activates this topic through [ruler/house]; it
> indicates a window of emphasis, not a guaranteed event.

If the fact sheet does not contain occupants, configurations, exact degree contacts, bounds
or term rulers, do not invent them. Say which layer is unavailable.

## 10. Source and provenance notes

- **Vettius Valens, *Anthologies***: major early evidence for Fortune, Daimon, Eros and
  Necessity; uses a formula family for Eros/Necessity different from Paulus. Valens gives
  Lots operative roles in natal interpretation, profections and timing.
- **Dorotheus of Sidon, *Carmen Astrologicum*** (as transmitted and discussed by later
  sources): relevant to the Lot of Eros in friendship and relationship contexts; do not
  attribute a formula where the cited passage gives none.
- **Paulus Alexandrinus, *Introduction*, ch. 23**: the seven-Lot sequence and formulas used
  by this package. The later commentary tradition associates the *Panaretos* with Hermes;
  do not present that attribution as established authorship.
- **Antiochus of Athens**, fragments preserved through later transmission: a list associating
  the Lots with planetary topics and descriptions; source transmission is indirect.
- **Firmicus Maternus, *Mathesis***: another Eros/Necessity formula variant; its assignments
  reverse Valens's Eros/Necessity orientation.
- **Dorian Gieseler Greenbaum, “From Love to Desire: The Lot of Eros in Hellenistic
  Astrology,” MHNH 15 (2015), pp. 85–116**: modern specialist study of the Eros formula
  traditions, ancient documentary charts and interpretive history.
- **Greenbaum & Jones, “P.Berl. 9825” (2017)**: documentary horoscope evidence for the
  Paulus seven-Lot set in a chart dated 319 CE; the article stresses how unusual this full
  set is in the surviving documentary record.

The guide's interpretive profiles are a cautious modern synthesis of these materials. They
must not be represented as verbatim quotations or as a single universally agreed doctrine.
