# 90 · Output templates and worked patterns

Templates are skeletons; adapt length to the user. Evidence goes in brackets after a
claim, using fact-sheet terms. Plain-language first, jargon explained once.

## A. Natal reading (traditional)

```
Data note: [zodiac=<...>, ayanamsa=<...>, house_system_core=<...>; time sensitivity: ASC holds for N min earlier / M later (None = >6h)]. Frame: Hellenistic, whole-sign houses, sign-based aspects.

Shape of the chart: day/night, sect light and its condition; rising sign, chart ruler,
its house and condition. (2–4 sentences)

Core themes (3–5):
1. <theme> — what it means in life terms. [fact; fact; fact]
2. …

Topics (only those asked or clearly emphasised):
- Self & body: …   [ASC, lord, 1st, Moon]
- Mind & speech: … [Mercury, Moon, 3rd/9th]
- Money: …         [2nd + lord, Fortune + lord, 11th from Fortune]
- Work & reputation: … [10th + lord, MC, Spirit, praxis planets]
- Love & partnership: … [7th + lord, Venus/Mars, Eros]
- Home & family: … [4th + lord]
- Friends & groups: … [11th + lord]
- Retreat & hidden matters: … [12th + lord]

Tensions and their resolution: <the strongest contradiction, which side wins, how>.

What this is: a symbolic reading in the <frame> tradition; not a prediction or a diagnosis.
```

## B. Natal reading (modern psychological)

Cover the Big Three, chart ruler, angular planets, tight aspects to personal planets, patterns, element/modality balance, and nodes in that order. For each factor, give its gift, challenge, and growth suggestion.

## C. "This year"

```
Data note & frame: [zodiac=<...>, ayanamsa=<...>, house_system_core=<...>; sensitivity].
  Declare frame: Hellenistic (profection + ZR) / Hellenistic–Medieval hybrid (+ Firdaria,
  Solar Return) / Traditional–Modern hybrid (+ outer transits, progressions, lunations).
Year frame: profection age N → H<k> <sign>, lord of the year <planet> [natal condition].
Chapter: ZR Spirit <L1/L2> (+peak/loosing); ZR Fortune <L1/L2>; (if hybrid) Firdaria <L1/L2>.
Solar return (if hybrid/requested, cast for <place>): ASC <sign> in natal H<k>; angular: <planets>.
Background (all year): <slow traditional/modern transits, clearly labelled by frame>.
Windows (from clusters):
- <start–end>: <plain-language theme>. Why: <technique A>, <technique B>, <technique C>.
- …
Quieter stretches: <optional>.
Caveat: heuristic forecast scores rank attention, not probabilities; windows of emphasis,
  not guaranteed events; house-based parts depend on birth time.
```

Translate every technical item into plain words in the main text; put dates and
technical labels in a compact appendix if the user wants them.

## D. Place comparison

```
Goal: <career / relationship / home / fresh start>  → angle: <MC / DSC / IC / ASC>
Candidates: <A, B, C> (via Subject.relocated(lat, lon); ACG lines/parans not computed)
For each: relocated ASC sign + chart ruler condition; planets near relocated angles
  (ASC/MC/DSC/IC); relocated house placements (r.house_placements()); (optional)
  relocated solar-return angles via forecast(..., location=(lat, lon)).
Ranking with trade-offs; reminder that practical factors dominate.
```

## E. Synastry

```
Data note: [both birth times verified, or untimed protocol per 50-relationships.md §4].
  Computed in code via sep(p1.lon, p2.lon) and s1.house_of(p2.lon) / s2.house_of(p1.lon).
Overall dynamic (2–3 sentences, both directions).
Strong bonds: [tight inter-aspects ≤2–4° involving lights/angles/Venus/Mars/rulers]
Friction points and how they can work: […; check Saturn's natal sect/dignity]
Directional house overlays: A→B vs B→A (one-way only if one birth time is unknown).
Optional midpoint / composite notes (only if explicitly computed in code; state near/far method; otherwise omit).
No verdicts; dynamics only.
```

## F. Horary answer

```
Question & chart moment [house_system="R" or "W"].
Considerations: [early/late ASC, Saturn in 1st/7th; VOC Moon / via combusta / planetary hours if computed via code, otherwise omit].
Significators: querent = <planet> (+ Moon), quesited = <planet> (house <k>).
Judgment: yes / no / conditional — because <perfection/obstacle + reception>.
Timing (approximate): <units by modality/angularity>.
Confidence and limits.
```

## G. Vedic (Jyotisha) natal + dasha reading

```
Data note: [ayanamsa=<True Chitra Paksha / LAHIRI / ...>, whole-sign bhavas; time
  sensitivity noting D9 (~13 min) / D60 (~2 min) caution; suppress D1/D9 lagna if unknown].
  Frame: Vedic (Jyotish), 9 grahas, graha drishti.
D1 Rashi frame: Lagna <sign> + lord condition; Moon <sign>, nakshatra/pada; Sun;
  Panchanga highlights (tithi, nakshatra, yoga, karana, vaara); functional benefics /
  malefics / Yogakaraka by Lagna.
D9 Navamsha check (if time verified): D1 vs D9 dignity, Vargottama placements.
Strength & transit resilience: Shadbala (Rupas vs MIN_REQUIRED_SHADBALA) & Bhava Bala;
  Ashtakavarga SAV (>30 well-resourced / <25 thinner support).
Active chapter: Vimshottari Mahadasha / Antardasha / Pratyantardasha + Dasha Lagna axis;
  Gochara (slow transits weighted by BAV ≥4 vs ≤3).
Limits: no unverified named yogas, no upayas/remedies, no fatalism or medical/financial verdicts.
```

## H. Electional evaluation

```
Goal & target house/significator: <business launch / contract / travel / ...> → H<k>.
Candidate windows (2–3 moments compared):
1. <datetime, place>: angles & Moon free of contrary malefics; Moon phase/dignity/next
   application; ASC & ASC lord condition; topic house & lord; natal coordination.
   (Note VOC Moon, via combusta, and planetary day/hour only if computed via code; otherwise omit.)
2. …
Trade-offs & ranking; reminder that real-world feasibility comes first.
```

## I. Lunation / eclipse check

```
Window & location: <start–end>, <lat/lon> (via horoskopos.lunations / find_eclipses).
Key lunations & eclipses:
- <date> <new/full moon | eclipse kind/etype> at <deg sign> → natal H<k> (or axis H<a>/H<b>);
  tight natal contacts; lunation ASC/MC & ruler; active time-lord links.
Progressed lunation (optional): <phase, elongation, last/next syzygy>.
Caveat: heuristic lunations scores rank attention, not probabilities; windows of emphasis,
  not guaranteed events.
```

## J. Unknown birth time reading

```
Data note: [birth time unknown — placeholder 12:00 local used for ephemeris; zodiac=<...>,
  ayanamsa=<...>, house_system_core=<...>].
  Suppressed: angles, houses, house_rulers, lots, profections, zodiacal_releasing, D1/D9 lagna.
Usable chart frame: planets by sign; Moon's ~12–15°/day sign/degree range (aspects within
  range only); planet-to-planet aspects; solar phase / orientality; essential dignities
  independent of houses and horizon sect.
Core themes (3–5): <theme> [fact; fact].
Topics (sign/significator level only): mind (Mercury), love/values (Venus/Mars), drive/limits
  (Mars/Saturn/Jupiter).
Limits: house placement, sect, and timing tools requiring ASC/Moon degree are omitted until
  a verified birth time is provided.
```

## Worked pattern

Illustrative example from a real fact sheet:

Facts: night chart; ASC Pisces; Jupiter in Pisces in H1 (domicile, +5); Moon in Pisces H1
applying to Jupiter (received); Mercury, Venus, Mars in Leo H6 (averse to ASC); Sun Virgo
H7 in mutual reception with Mercury (no aspect); Saturn Taurus H3 overcomes the Leo planets
by square.

Good synthesis:
> The chart's centre of gravity is a strong, protected self (chart ruler Jupiter dignified
> on the Ascendant, the sect light applying to it and received by it). Its creative and
> working faculties sit in a sign the Ascendant cannot see (Leo in the 6th, in aversion),
> and Saturn presses on them from the superior square: output tends to be earned, shaped
> and delayed before it shows. The Sun–Mercury reception gives that output a quiet route
> to partners and the public (7th) even without a direct aspect.

Bad synthesis (avoid): listing "Jupiter in Pisces means you are spiritual; Mars in Leo
means you are proud; Venus in Leo means you love drama" — sign-cookbook lines with no
weighting, no sect, no aversion, no reception, and Barnum-level generality.

## Style rules

- Lead with the strongest repeated theme and end with user agency rather than fate.
- Prefer concrete life-domain language over planet names in the main text.
- Keep the technical appendix optional.
- One clear sentence of epistemic honesty is enough; do not lecture.
