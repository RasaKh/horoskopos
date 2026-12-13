# 41 · Places and relocation

Use with `00-core.md` and `01-significations.md`. Location changes **angles and houses**,
never planet positions or aspects between planets. A natal promise does not disappear by
moving; relocation shifts which parts of the chart become angular and louder in daily life.

## 1. Computed vs uncomputed in `horoskopos`

- **Built in:** `Subject.relocated(lat, lon)` (same UTC instant, recomputed angles and house cusps) + `build_facts(relocated_subject, ...)` + `forecast(s, start, end, location=(lat, lon))` + `lunations(s, start, end, location=(lat, lon))`.
- **NOT built in:** **astrocartography (ACG) map lines/contours**, **parans** (latitude crossings), and **local-space lines**. Never invent ACG coordinates, parans, or local-space azimuths.

## 2. Concrete relocation & timing workflow

1. **Cast relocated chart(s):** `r = s.relocated(lat, lon, name="Destination")` (for high latitudes, see polar cautions below).
2. **Build relocated facts:** `f = build_facts(r, schools=("traditional", "modern"), when=...)` and compare against the natal chart:
   - New rising sign and chart ruler;
   - Planets becoming angular (within ~5° of ASC/MC/DSC/IC, or in whole-sign houses `1, 10, 7, 4`);
   - Which houses key natal rulers and benefics/malefics move into.
3. **Optional destination timing:** `forecast(s, start, end, location=(lat, lon))` (and `lunations(..., location=(lat, lon))`) casts solar/lunar returns and lunation charts for the candidate coordinates.
4. **Polar latitude cautions (`polar_fallback` & `houses_reversed()`):** inside the polar circles (~66.5° N/S), quadrant systems (`"P"`, `"K"`, etc.) can fail with `PolarHousesError`. Pass `polar_fallback="O"` (e.g., Porphyry) on `Settings` or use `"W"` (Whole Sign) / `"E"` (Equal); inspect `r.effective_house_system` and `r.houses_reversed()` (at extreme latitudes house cusps can run backwards along the ecliptic—`house_of()` still resolves placements, but disclose any fallback or cusp reversal and lean on whole-sign houses + MC/ASC rather than quadrant intermediates).

## 3. Rules of thumb for relocated charts

- **Benefics** (especially the benefic of sect) angular in the relocated chart = easier, visible support.
- **Malefic contrary to sect** angular = that place makes its themes louder and more demanding.
- **Chart ruler** well-dignified and placed in relocated 1st/10th = stronger sense of personal agency there.
- **Topic angles:** career/public visibility = MC; self/health/new start = ASC; partnership = DSC; home/roots = IC.
- **Traditional caveat:** many traditional astrologers hold that natal houses govern the life permanently and relocation only modifies angles; modern practice gives relocation greater weight. State which view you are using.

## 4. Astrocartography (ACG)

Conceptual reference only, based on Jim Lewis's system:

- **ACG lines** map where a planet was rising (ASC), setting (DSC), culminating (MC), or anti-culminating (IC) at the birth instant (often discussed within ~300–500 km of a line; MC/IC lines are meridians, ASC/DSC lines curve). Because `horoskopos` does not generate ACG map lines, evaluate candidate cities directly via `s.relocated(lat, lon)` and check which planets lie near the relocated angles.
- **Planet × angle themes:** Venus MC = recognition through art, charm, public rapport; Saturn ASC = seriousness, duty, structure; Jupiter DSC = supportive partners; Mars IC = drive or friction at home; Sun MC = visibility, leadership; Moon IC = feeling rooted; Uranus = disruption/innovation; Neptune = inspiration/ambiguity; Pluto = intensity/power dynamics.
- **Parans and local-space lines:** not computed by `horoskopos`; do not invent them.

## 5. Choosing a place & birthday travel

1. **Match goal to angle:** map the user's aim to ASC, MC, DSC, or IC, then compare 2–3 candidate cities with `s.relocated(lat, lon)` + `build_facts(...)`.
2. **Weigh trade-offs:** note both supportive angularity and which challenges become louder; real-world constraints (visas, work, safety, cost, language, family) always outrank chart factors.
3. **Solar-return location ("birthday travel"):** casting a solar return at `location=(lat, lon)` via `forecast(s, start, end, location=(lat, lon))` shifts the return's ASC/MC and angular planets (not its planetary longitudes). Compare candidates by return ASC sign (and its natal house), angular planets, and return chart ruler, and disclose that birthday-travel efficacy is debated even among astrologers.

## 6. Mundane location

For questions about a city or country's own prospects, see `61-mundane.md` (ingress charts, foundation charts). A personal relocation chart and a place's mundane chart are separate things.
