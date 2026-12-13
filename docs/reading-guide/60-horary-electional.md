# 60 · Horary and electional

Use with `00-core.md`, `01-significations.md`, and `11-medieval.md`. Both branches cast a
chart for a moment other than birth: **horary** = the moment a sincere question is asked
and understood by the astrologer; **electional** = choosing a future moment to begin an
enterprise.

## 1. Computed vs uncomputed in `horoskopos`

- **Built in:** `Subject(..., house_system="R")` (Regiomontanus, classical for horary; or `"W"` Whole Sign) + `Traditional(s)` (`aspects(mode="degree", orbs="moiety")`, `dignities(triplicity="lilly")` or `"dorothean"`, `receptions()`, `solar_phase()`, `house_rulers()`, `enclosures()`, `placements()`).
- **NOT built in:** **Void-of-Course (VOC) Moon** detection, **planetary days and hours**, ***via combusta*** flagging, and **automated electional window search**. Never invent or guess VOC status or planetary hours—either compute them explicitly via a small Python helper from `Subject.positions()` / sunrise–sunset, or state clearly that they are not in the computed facts.

## 2. Horary workflow (Lilly-style)

1. **Cast the chart** for the moment and location the question is received (`house_system="R"` by default in Lilly; state the house system).
2. **Radicality & strictures (considerations before judgment):** these are **cautions to pause and verify**, not mechanical prohibitions against reading:
   - **ASC in the first ~3° or last ~3° of a sign:** too early (matter not yet ripe, key facts missing) or too late (decision already made or beyond the querent's control).
   - **Saturn in the 1st or 7th:** traditional warning of heaviness, delay, or difficulty in judgment/communication (unless Saturn is itself a primary significator in the question).
   - **Moon in the *via combusta* (15° Libra – 15° Scorpio):** turbulent, anxious, or unsettled emotional state surrounding the question.
   - **Moon Void of Course (VOC):** the Moon makes **no more applying Ptolemaic aspects** before leaving its current sign, which traditionally indicates "nothing comes of the matter" (unless the querent *wants* nothing to happen, or strong perfection occurs independently between the primary significators; note traditional exceptions in Cancer, Taurus, Sagittarius, Pisces).
3. **Assign significators:**
   - **Querent:** lord of the 1st house, plus the **Moon** as co-significator (unless the Moon rules the quesited, in which case keep roles clear); the Sun/other planets in the 1st add colour.
   - **Quesited:** lord of the relevant house (e.g., 7th partner/opponent, 10th job/authority, 2nd money/movable property, 4th real estate/parents/end of the matter, 6th employees/small animals/illness, 11th hopes/friends, 12th hidden matters/retreat).
4. **Turning the chart (derived houses):** for questions about someone else's affairs, count from their primary house as the 1st:
   - Partner's money = 2nd from 7th = **8th**;
   - Partner's job/career = 10th from 7th = **4th**;
   - Sibling's partner = 7th from 3rd = **9th**;
   - Boss's or company's finances = 2nd from 10th = **11th**;
   - Child's study or travel = 9th from 5th = **1st**;
   - Opponent's hidden allies/secrets = 12th from 7th = **6th**.
5. **Perfection (how the matter comes about):** check whether the querent's significator and quesited's significator complete an applying Ptolemaic aspect **within their current signs** before either changes sign or turns retrograde:
   - **Direct perfection:** applying conjunction, sextile, square, trine, or opposition (`Traditional.aspects(mode="degree", orbs="moiety")`). Squares and oppositions can still perfect ("yes, with effort, delay, or tension"), especially with reception; trines/sextiles flow more easily.
   - **Translation of light:** a faster planet (often the Moon) separates from one significator and applies within sign to the other, and carries the connection through an intermediary.
   - **Collection of light:** both primary significators apply to a slower planet that receives them, and bring the matter together through a third party or institution.
   - **Reception:** perfection with mutual or strong reception supports satisfaction; perfection with *no* reception or malefic pressure warns of regret or heavy strings attached.
6. **Obstacles to perfection:**
   - **Prohibition:** a third planet completes an aspect to one significator before the two primary significators can meet.
   - **Refranation:** the applying planet stations retrograde before the aspect reaches exactness.
   - **Frustration:** the faster planet changes sign (or meets another aspect that disrupts the pattern) before perfecting the target aspect.
   - **Abscission (cutting off light):** an intervening planet cuts off the light between significators before perfection completes.
   - **Combustion (`≤ 8.5°` of Sun, non-cazimi) / under the beams (`≤ 15°`):** weakens, hides, or overwhelms a significator (unless the Sun itself is a primary significator).
7. **Moon's narrative:** read the Moon's **last separating aspect** (what just happened) and its **next applying aspect(s)** before leaving its sign (how events unfold).
8. **Timing & answer format:** degrees to exact perfection mapped to sign/house speed are **rough qualitative estimates only** (cardinal/angular = fast, mutable/succedent = medium, fixed/cadent = slow). Lead with a clear conditional verdict supported by 2–3 decisive testimonies, and decline horaries on death, medical diagnosis, pregnancy, legal guilt, or spying on third parties.

## 3. Electional priority hierarchy (choosing a start time)

Rank candidate moments in this order (real-world feasibility always comes first):

1. **Protect angles & Moon from malefics:** keep the malefic contrary to sect (and ideally both Saturn and Mars, unless one signifies the enterprise and is well-dignified) off the angles (`1, 4, 7, 10`) and not afflicting the Moon or ASC lord.
2. **Fortify the Moon:** waxing (increasing in light) for growth/launches (waning for endings/clearing); **not VOC**; free of combustion/under the beams; out of the *via combusta*; not conjunct the South Node; ideally dignified or well-received and applying to a benefic or the topic ruler.
3. **Strengthen the ASC & chart ruler:** rising sign suited to the purpose; ASC outside the first/last ~2–3°; ASC lord direct, swift, free of the beams, angular or succedent, dignified or received.
4. **Fortify the topic house & its lord:** 10th for career/business launch, 7th for contracts/marriage, 2nd for purchases/commerce, 4th for property/home, 9th for travel/study/publishing (and keep Mercury direct/uncombust for signing/communications).
5. **Coordinate with the native's natal chart:** avoid placing the election's malefics on the native's natal angles, luminaries, or active lord of the year; prefer aligning the election's ASC, MC, or benefics with the native's natal benefics, chart ruler, or angles.
6. **Planetary day & hour (optional):** if used, match the day/hour ruler to the enterprise (compute externally, as `horoskopos` does not compute planetary hours).

Present 2–3 candidate windows with explicit trade-offs, since no electional chart is perfect.
