# 11 · Medieval and Renaissance module

Covers Persian–Arabic, Bonatti, and Lilly practice. Use with `00-core.md`, `01-significations.md`, and ideally `10-hellenistic.md`. This
layer adds degree-based aspect doctrine with moiety orbs and application, Lilly-style
essential dignity scoring, reception/perfection mechanics, and medieval timing context.

## 1. Computed vs uncomputed in `horoskopos`

- **Computed (`horoskopos.traditional` & `horoskopos.timelords`):**
  - Lilly essential dignity scoring (`dignities(triplicity="dorothean")` or `"lilly"`, `lilly_score`);
  - **Egyptian bounds** (`BOUNDS`, `bound_lord()`) and Chaldean decans/faces (`face_lord()`);
  - **Moiety orbs** (`aspects(mode="degree", orbs="moiety")`) with `applying` and `out_of_sign` flags;
  - **Receptions** (`receptions()`), **enclosures** (`enclosures()`), **dispositor chains** (`dispositors()`), **solar phase** (`solar_phase()`), **house rulers** (`house_rulers()`), **7 Hermetic lots** (`lots()`), and **Abu Ma'shar Firdaria** (`firdaria()`).
- **NOT computed:** **almuten figuris**, **accidental dignity point totals**, **temperament tallies**, **antiscia / contra-antiscia**, **planetary days/hours**, or **extended (25+) Arabic parts**. Never invent scores, almutens, antiscia, or uncomputed parts; either rely on the computed raw conditions (`placements`, `solar_phase`, `enclosures`, `house_rulers`) or explicitly note what is unavailable.

## 2. Aspects by degree (moieties)

- Each planet has a half-orb (**moiety**); two planets "join" when their distance from an exact Ptolemaic aspect (`0°, 60°, 90°, 120°, 180°`) is within the **sum of their moieties**: Sun `7.5°`, Moon `6.0°`, Mercury `3.5°`, Venus `3.5°`, Mars `3.75°`, Jupiter `4.5°`, Saturn `4.5°` (Lilly-style; outer planets `2.5°` only if `include_outer=True`).
- `aspects(mode="degree", orbs="moiety")` flags `out_of_sign=True` when the degree orb holds across non-aspecting signs; most medieval authors treat out-of-sign contacts as weaker or incomplete, so label them clearly.
- **Application vs separation:** a faster planet applying to a slower one = the matter is developing; separating = it has passed. The Moon's next applying aspect describes what unfolds next.

## 3. Essential dignity scoring and variants

| Dignity | Points | Debility | Points |
|---|---|---|---|
| Domicile | +5 | Detriment | −5 |
| Exaltation | +4 | Fall | −4 |
| Triplicity (sect lord) | +3 | Peregrine (no essential dignity) | −5 |
| Bound / term | +2 | | |
| Face / decan | +1 | | |

- **Scores rank within one chart only;** they are not percentages or moral grades.
- **Egyptian vs Ptolemaic bounds:** `horoskopos` implements **Egyptian bounds** (`BOUNDS` in `horoskopos.traditional`). Ptolemy's term table differs by a few degrees in several signs; state that Egyptian bounds are used.
- **Dorothean vs Lilly triplicity:**
  - `triplicity="dorothean"` (package default): uses all three Dorothean lords (day, night, participating); the primary sect lord receives `+3` (`"triplicity"`), while the other two lords receive `0` (`"triplicity_secondary"`), which still saves a planet from being **peregrine** (`−5`).
  - `triplicity="lilly"`: uses Lilly/Ptolemy's day/night lords (with Mars governing water signs by both day and night, and no participating lord) to match strict Lilly point tables. State which variant was run.
- **Peregrine planets** act like travellers without host status: examine their domicile lord's condition and whether host and guest see each other.

## 4. Accidental dignity (qualitative reference — no point totals computed)

In Lilly-style practice, accidental condition reflects **power to act** (distinct from essential dignity):
- **Strong / active:** angular (`1st, 10th`, then `4th, 7th, 11th`), direct and swift in motion, cazimi (`≤ 17'`), partile conjunction with Jupiter/Venus or North Node, Moon increasing in light.
- **Weakened / impeded:** cadent (`12th`, then `6th, 8th`), retrograde or slow, combust (`≤ 8.5°`) or under the beams (`≤ 15°`), enclosed/besieged by malefics (`enclosures`), conjunct South Node, or conjunct hard fixed stars (`star_contacts`, e.g., Algol within ~1–5°).

Because `horoskopos` does **not** compute numeric accidental-dignity scores, read the raw conditions directly from `placements()`, `solar_phase()`, `enclosures()`, and `star_contacts()` and express them qualitatively (e.g., *"angular in the 10th and swift, though combust"*).

## 5. Dispositors and perfection

- **Final dispositor** (`dispositors().final_dispositors`): if one planet ends every rulership chain in its own sign, it is the chart's structural anchor; a **mutual loop** (`mutual_loops`, e.g. Sun ↔ Mercury) shows two planets sharing executive authority. (Note that `horoskopos` does not compute **almuten figuris**; do not claim one unless computed explicitly from the five hylegical degrees.)
- **Reception** (`receptions()`): a planet in the domicile or exaltation of a planet it aspects is received by that host, softening friction and inclining the host favourably toward the received planet's matter. Mutual reception in aspect is a strong cooperative bond.
- **Perfection** (how an outcome comes together—used in horary and natal synthesis):
  - **Direct application** within sign;
  - **Translation of light** (faster planet separates from one significator and applies to the other);
  - **Collection of light** (both significators apply to a slower planet that receives them).
- **Obstacles:** prohibition, refranation, frustration, abscission, combustion, and (in horary) Void-of-Course Moon (see `60-horary-electional.md`).

## 6. Classical extras (uncomputed in `horoskopos`)

If a user asks about **temperament** (choleric/sanguine/melancholic/phlegmatic), **antiscia / contra-antiscia** (solstice/equinox mirror degrees), **planetary hours/days**, or **extended Arabic parts** beyond the seven Hermetic lots, state clearly that `horoskopos` does not compute them automatically (never invent them; only discuss if explicitly calculated in a separate helper, and treat temperament strictly as a classical typology rather than a medical/psychological diagnosis).

## 7. Medieval natal checklist

1. Compare **chart ruler** and **final dispositor** (or mutual loops): do they align or pull in different directions?
2. Identify the strongest and weakest planets by **combined essential dignity (`lilly_score`) + raw accidental conditions** (`angularity`, `solar_phase`, `retrograde`, `enclosures`).
3. Check **house lords**: placement, essential condition, aspect to their own houses (`lord_sees_house`), and **receptions**.
4. Read the **Moon's separations** (past context) and **next applications** (unfolding direction).
5. Evaluate topic significators (house lord, natural ruler, relevant Hermetic lot) and whether they connect by direct aspect, translation, or collection.
6. Layer timing via **profections**, **Firdaria** (Abu Ma'shar), and **solar returns** (`40-timing.md`), explicitly labelling Persian/medieval vs Hellenistic components.
