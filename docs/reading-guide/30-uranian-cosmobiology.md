# 30 · Uranian astrology and Cosmobiology

Based on Witte and Ebertin. Use with `00-core.md` and `01-significations.md`. Frame: midpoints, hard aspects on the
90°/45° dial, and solar-arc context.

## 1. Computed vs uncomputed in `horoskopos`

- **Computed (`horoskopos.facts.midpoint_hits(s, orb=1.5, outer=True)` / `uranian_midpoints`):**
  - **Nearer midpoints** (`A/B`) on the **90°/45° dial** (hard aspects `0°, 45°, 90°, 135°, 180°`), default **`orb ≤ 1.5°`**;
  - Includes **`TRAD + OUTER + North Node + ASC + MC`** (i.e., direct planetary pictures `C = A/B` where a natal point contacts a natal midpoint).
- **NOT computed:**
  - **Aries Point (`0° Cardinal` / `0° Aries`)** hits (unless checked explicitly against the `0°, 90°, 180°, 270°` cardinal axis from computed longitudes);
  - **Hamburg Transneptunian Points (TNPs)** (*Cupido, Hades, Zeus, Kronos, Apollon, Admetos, Vulkanus, Poseidon*) — not astronomical bodies and not included in `horoskopos`;
  - **Midpoint-to-midpoint equations (`A/B = C/D`)**, **22.5° / 11.25° harmonics** (16th/32nd), **solar-arc-to-midpoint** hits, and **transit-to-midpoint** hits (`forecast()` reports solar-arc hard hits to natal angles, luminaries, and chart ruler only, not to midpoints).
  - Never invent TNP positions, midpoint-to-midpoint equations, or arc-to-midpoint hits.

## 2. Core concepts & orbs

- **Midpoint `A/B`:** the nearer halfway point between A and B, which combines the principles of both planets.
- **Planetary picture `C = A/B`:** C stands at `0°, 45°, 90°, 135°, or 180°` from `A/B`. Read as: *"A combined with B, expressed or activated through C."*
- **90° / 45° dial:** folds the zodiac by `45°` (`90°` dial merges `0°/90°/180°` and treats `45°/135°` as the semi-square/sesquiquadrate axis) so all hard contacts align visually.
- **Orbs:** lead with **`≤ 0.5°`** (tight core), treat `≤ 1.0°` as strong, and use `1.0°–1.5°` as supporting context only.

## 3. Midpoint-tree grouping protocol (how to read)

The `uranian_midpoints` list is long by design; never read 20 isolated pairs one by one:

1. **Prioritise personal focal points:** filter first for pictures where `C` (or `A/B`) involves **`MC`, `ASC`, `Sun`, `Moon`, or `North Node`**.
2. **Group by focal point into a midpoint tree:** collect all hits on the same focal point (e.g., all `MC = ...` or `Sun = ...`), ranked by tightest orb (`≤ 0.5°` first).
3. **Spot recurring 3-point triads:** when the same three bodies permute across trees (e.g., `MC = Mars/Uranus` alongside `Uranus = Sun/MC`), treat that triad as a primary signature.
4. **Synthesise 2–3 core themes (5–8 pictures max):** read the midpoint pair first (underlying theme), then the focal point (channel of expression).

## 4. Keyword sketch (paraphrased from Cosmobiology usage)

| Pair | Theme |
|---|---|
| Sun/Moon | partnership principle, inner integration, key relationships |
| Sun/Jupiter | confidence, expansion, recognition, vitality |
| Sun/Saturn | discipline, restraint, duty, soberness |
| Moon/Venus | warmth, affection, aesthetic sensitivity |
| Venus/Mars | desire, creative drive, passion |
| Venus/Jupiter | social ease, enjoyment, generosity |
| Mars/Saturn | disciplined effort, friction, endurance (never predict physical harm) |
| Mars/Uranus | sudden initiative, restlessness, originality (never predict accidents) |
| Jupiter/Saturn | structured growth, shifting fortunes, philosophical realism |
| Jupiter/Uranus | breakthroughs, inventive optimism, sudden opportunity |
| Jupiter/Neptune | idealism, imagination, speculation (watch wishful thinking) |
| Jupiter/Pluto | ambition, large-scale organisation, drive for influence |
| Saturn/Neptune | sober realism vs uncertainty, renunciation, patience |
| Uranus/Neptune | intuition, heightened sensitivity, unconventional insight |
| Neptune/Pluto | deep collective currents, subtle transformation |
| MC/ASC | self in relation to surroundings and public role |
| Node/anything | social contacts, alliances, shared ties around that theme |

Phrase every picture as a **psychological or behavioural tendency**; traditional Cosmobiology keywords can be stark (illness, separation, accidents), so never repeat them as deterministic predictions.

## 5. Timing in this school

Cosmobiology relies on **solar-arc directions** (all points advance by the progressed Sun's arc, `~1°/year`, `≤ 1°` orb) and slow-planet transits. In `horoskopos`, `forecast()` computes solar-arc conjunctions, squares, and oppositions to **natal angles, luminaries, and the chart ruler**—it does **not** compute solar-arc or transit hits to natal midpoints. State that scope clearly when timing a Uranian/Cosmobiology reading.
