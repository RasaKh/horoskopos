# 70 · Vedic (Jyotish) module

Use with `00-core.md` and `01-significations.md`. Do not mix Western time lords,
tropical signs, or modern outer-planet rulerships into a Vedic reading without
explicitly declaring a hybrid frame.

## 1. Setup & package scope

`horoskopos_core.vedic.calculate_birth_chart(eph, birth_date, latitude, longitude, ..., dasha_depth=3, dasha_as_of=None)` provides a full Jyotisha engine that computes the D1 Rashi chart and divisional charts (**D1–D60** in `divisional_charts`); **Panchanga** (`tithi`, `nakshatra`, `yoga`, `karana`, `vaara`); **dignities**, **Graha Drishti** aspects, **Shadbala** (`Rupas` vs `MIN_REQUIRED_SHADBALA`), and **Bhava Bala**; **Ashtakavarga** (individual `bhav` and total `sav`); and **Vimshottari Dashas** (`dashas.balance`, `dashas.all`, `dashas.current`, `dashas.upcoming` up to `dasha_depth=3`: Mahadasha, Antardasha, and Pratyantardasha, anchored to `dasha_as_of` when supplied).

For ayanamsa, `calculate_birth_chart` uses **True Chitra Paksha** (apparent Spica at `180°`, the star-anchored Lahiri/Chitrapaksha variant) by default and does not accept an `ayanamsa` argument. By contrast, `horoskopos.Subject(..., zodiac="sidereal", ayanamsa="LAHIRI", house_system="W")` supports all **23 ayanamsas** (`LAHIRI`, `TRUE_CITRA`, `KRISHNAMURTI`, `RAMAN`, `FAGAN_BRADLEY`, etc.). Sidereal longitudes sit ~24° earlier than tropical today; state which ayanamsa produced the chart.

The nine grahas are Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn, Rahu (North Node), and Ketu (South Node); outer planets are not used. Houses are whole-sign bhavas: Lagna (ascendant) is the 1st bhava, and each whole sign is one house.

## 2. Core doctrine & Graha Drishti

The dignity hierarchy runs from deep exaltation and exaltation through moolatrikona, own sign, and friend's, neutral, or enemy's sign (Parashari natural + temporary = *panchadha maitri* in strength tables) down to debilitation and deep debilitation.

Every graha casts a full 7th-house aspect (**Graha Drishti**), and three have special aspects: Mars (`4, 8`), Jupiter (`5, 9`), and Saturn (`3, 10`). As a package convention in `horoskopos_core.vedic.aspects` (`PLANETARY_ASPECTS`), `Rahu` and `Ketu` cast `[5, 9]` aspects only (no `7`th). Some Jyotish schools give nodes a `7`th (or `5, 7, 9`, or no drishti); interpret from the computed `aspects` while noting this convention if asked.

| House group | Houses | Role |
|---|---|---|
| *Kendras* | `1, 4, 7, 10` | angular pillars, visibility, action |
| *Trikonas* | `1, 5, 9` | dharma, fortune, purpose, protective grace |
| *Dusthanas* | `6, 8, 12` | friction, struggle, vulnerability, hidden or transformative expense (also service, research, foreign/retreat) |
| *Upachayas* | `3, 6, 10, 11` | houses that grow stronger with effort and time |

Never judge a graha solely as "good" or "bad" by its natural class; classify functional benefics and malefics by Lagna lordship first:
- Lords of *trikonas* (`1, 5, 9`) are functional benefics; a planet owning **both** a *kendra* and a *trikona* (e.g., Mars for Cancer/Leo, Venus for Capricorn/Aquarius, Saturn for Taurus/Libra) is a **Yogakaraka** (high functional agency).
- Lords of `3, 6, 11` and `8, 12` carry functional friction or dusthana baggage (except when dual lordship with a trikona overrides, e.g., Lagna/9th/5th).
- Natural benefics (Jupiter, Venus, waxing Moon, unafflicted Mercury) owning *kendras* (`4, 7, 10`) without a trikona acquire *kendradhipati* neutrality/burden and require nuanced reading.

Natural karakas: Sun (soul, father, authority), Moon (mind, mother, nourishment), Mars (courage, siblings, property-energy), Mercury (intellect, speech, trade), Jupiter (wisdom, children, counsel), Venus (spouse, arts, comfort), Saturn (discipline, longevity, labour), Rahu (appetite, unconventionality, foreign), and Ketu (detachment, insight, abstraction).

## 3. D1 Rashi & D9 Navamsha protocol

1. **D1 first, D9 second:** D1 establishes manifest circumstances, house lordships, drishti, and Shadbala; **D9 (Navamsha)**, which divides each sign into nine `3°20'` parts, shows inner resilience, dharma, partnership capacity, and how a planet's promise matures over time.
2. **D1 vs D9 dignity comparison:**
   - Strong in both D1 and D9 indicates sustained capacity across life.
   - Strong in D1 but debilitated or in an enemy sign in D9 indicates an outward start or initial promise that faces hidden wear or requires conscious maintenance.
   - Weak in D1 but exalted or in an own sign in D9 indicates early struggle or delay that steadies and strengthens with maturity.
3. **Vargottama:** a graha occupying the **same sign in D1 and D9** gains stability and consistency, though stability does not equal ease. A Vargottama functional malefic or dusthana lord delivers its own agenda consistently and does not act benevolently.
4. **Time sensitivity (critical):** D9 Lagna changes sign roughly every ~13 minutes (`3°20'` of ecliptic arc); **D10** (`3°00'`) shifts faster, and **D60** (`0°30'`, ~2 minutes) is ultra-sensitive. Never rest major claims on D9/D10/D60 ascendants or house placements unless the birth time is verified to the minute.

## 4. Panchanga (five limbs)

Read `panchanga` as the lunar-solar backdrop of temperament and rhythm:

| Limb | Scope and reading |
|---|---|
| Vaara (weekday) | Sun through Saturn; tints basic vitality and style of action. |
| Tithi (lunar day, 12° Moon–Sun steps) | Distinguish **Shukla** (waxing, 1–15) vs **Krishna** (waning, 1–15) *paksha*: waxing Moon strengthens lunar beneficence and outward growth, while waning Moon turns reflective or inward (very dark near Amavasya = sensitive Moon). Classical classes (*Nanda, Bhadra, Jaya, Rikta, Purna*) colour initiative and temperament. |
| Nakshatra (`13°20'`), lord, deity, and pada (`3°20'`) | The natal Moon's nakshatra sets the emotional baseline, mythic motif (`nakshatra_deity`), and starting Vimshottari Mahadasha lord; `pada` (1–4) maps directly to the Navamsha sign. Check Lagna and key graha nakshatras too. |
| Yoga (Sun + Moon sidereal sum / `13°20'`) | Background luni-solar harmony or friction of the birth moment. |
| Karana (half-tithi, 6°) | Practical work-style and execution tone. |

## 5. Shadbala & Bhava Bala

`horoskopos_core.vedic` computes six-fold planetary strength (`Shadbala`) and house strength (`bhava_bala`).

Read **Rupas** against `MIN_REQUIRED_SHADBALA` (Sun `6.5`, Moon `6.0`, Mars `5.0`, Mercury `7.0`, Jupiter `6.5`, Venus `5.5`, Saturn `5.0`; `MeetsRequirement`: `Yes`/`No`). Check *how* strength is earned via sub-scores (*Sthanabala* positional, *Digbala* directional, *Kaalabala* temporal, *Cheshtabala* motional/retrograde, *Naisargikabala* natural, *Drikbala* aspectual).

Because **strength does not equal beneficence**, treat Shadbala as a measure of a graha's **power to deliver** rather than whether its agenda is pleasant. A functional benefic below `MIN_REQUIRED_SHADBALA` has supportive intent with limited follow-through, while a strong functional malefic or dusthana lord can push its challenges forcefully. Always combine Shadbala with Lagna lordship and dignity.

**Bhava Bala** gauges a house's durability from house-lord strength, bhava digbala, and drishti. High `bhava_bala` with a strong lord indicates durable house affairs; low `bhava_bala` marks topics that need deliberate effort or external support.

## 6. Ashtakavarga (SAV & BAV)

Read `ashtakavarga.sav` (total bindus per sign, 337 total) and `ashtakavarga.bhav` (individual planet bindus per sign, 0–8).

In **SAV (Sarvashtakavarga)**, ~**28 bindus** per sign is average: signs with **> 30 bindus** are well-resourced and absorb life demands and transits with resilience, whereas signs with **< 25 bindus** have thinner baseline support so those house affairs feel more exposed or effort-intensive, especially during difficult transits.

For **BAV (Bhinna Ashtakavarga) in Gochara (transits)**, when Saturn, Jupiter, Mars, or the Sun transits a sign where its **own BAV score is ≥ 4** (especially 5–8), the transit tends to yield supportive or constructive openings; **≤ 3** (especially 0–2) signals friction, delays, or strain in that sign's natal house, even for Jupiter.

## 7. Vimshottari Dasha & Gochara synthesis

120-year nakshatra-based cycle (Ketu 7, Venus 20, Sun 6, Moon 10, Mars 7, Rahu 18, Jupiter 16, Saturn 19, Mercury 17), anchored at birth by the Moon's elapsed arc in its nakshatra (`dashas.balance`).

1. **Hierarchy:** **Mahadasha (MD)** sets the multi-year stage and main topics, **Antardasha (AD)** steers the active sub-chapter, and **Pratyantardasha (PD)** sharpens shorter windows.
2. **Assess each dasha lord:** combine (a) **functional nature & house lordships** from Lagna (and from Chandra Lagna / Moon sign), (b) **D1 placement, dignity, and Shadbala**, (c) **D9 condition**, and (d) **dispositor/aspects/conjunctions** (Rahu and Ketu also channel their sign lord and conjunct/aspecting planets).
3. **MD–AD mutual axis (*Dasha Lagna*):** treat the MD lord's natal sign as a temporary 1st house. AD lords in *kendra* (`1, 4, 7, 10`), *trikona* (`5, 9`), or `3/11` from the MD lord usually collaborate smoothly; **6/8 (*Shadashtaka*)** or **2/12 (*Dwidwadasha*)** axes between MD and AD lords commonly mark friction, pivots, or reorientation, even when both planets are natural benefics.
4. **Confirm with Gochara + Ashtakavarga:** dashas set the **promise** for a period; slow transits (Saturn, Jupiter, Rahu/Ketu; Sade Sati = Saturn in 12th/1st/2nd from natal Moon) over the natal Moon, Lagna, dasha lords, or their houses act as **triggers**, weighted by BAV (`≥ 4` vs `≤ 3`) and SAV (`> 30` vs `< 25`).

## 8. Anti-hallucination & ethics

- `horoskopos_core.vedic` does **not** detect or label named yogas (*Gajakesari*, *Budhaditya*, *Pancha Mahapurusha*, *Kemadruma*, *Raja*, *Dhana*, *Viparita Raja*, or *Kala Sarpa*). **Never cite a named yoga unless you have explicitly verified every defining condition** (signs, houses, lordships, aspects, combustion/cancellation *bhanga*) from the computed D1 fields.
- Never prescribe *upayas* (gemstones/*ratnas*, mantras, yantras, rituals, pujas, fasts, or charitable donations/*daan*) as astrological remedies.
- Never issue caste, gender, marital-doom (*Manglik/Kuja Dosha* fearmongering), medical, longevity, or financial verdicts; present charts as symbolic frameworks for reflection.
