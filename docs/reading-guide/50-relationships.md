# 50 · Relationships

Use with `00-core.md` and `01-significations.md`. Relationship astrology describes
**interpersonal dynamics**, not verdicts. Never tell someone to stay in or leave a
relationship based on charts.

## 1. Computed relationship data & the Code-First Synastry Rule

`horoskopos.relationships` provides computed synastry, composite, and Davison engines:
- `synastry(a, b, *, include_outer=True, orbs="modern", include_angles=True, include_nodes=True, unknown_time_a=False, unknown_time_b=False)` computes cross-chart aspects (with `out_of_sign` flags), directional `house_overlays` (`a_in_b` and `b_in_a`, reporting both `whole_sign_house` and `quadrant_house`), cross-chart `receptions` (mutual and one-way), and `sect_comparison`.
- `composite(a, b, *, include_outer=True, midpoint_method="near", unknown_time=False)` computes midpoint longitudes (`"near"` shorter arc or `"far"` opposite), flags `ambiguous=True` when the natal separation is `175.0°–180.0°`, computes composite `ASC` and `MC` when `unknown_time=False`, whole-sign houses from composite `ASC`, and internal composite aspects.
- `davison(a, b, *, name="Davison", settings=None)` returns a `Subject` in UTC at the exact midpoint Julian date `(a.jd_ut + b.jd_ut) / 2` and spherical great-circle midpoint `(lat, lon)`.
- `to_markdown(rel)` formats either `synastry()` or `composite()` into a compact Markdown summary for the prompt.

`horoskopos` provides no numeric relationship compatibility score. Under the **Code-First Synastry Rule**, an agent **MUST** compute synastry, composite, or Davison data in Python via `horoskopos.relationships` before interpreting, and must **NEVER estimate or compute synastry aspects, midpoints, or house overlays mentally from two separate fact sheets.** Build individual natal profiles first (`horoskopos.facts.build_facts` or `Traditional(s)`) so you know each planet's natal condition before reading how the two charts interact.

## 2. Synastry: what to weigh

1. **Tight orb hierarchy (lead with exactness):**
   - **≤ 2–3°** for **luminaries and angles** (Sun, Moon, ASC, DSC, MC, IC), which form the strongest structural ties.
   - **≤ 3–4°** for personal planets (Venus, Mars, Mercury).
   - **≤ 2°** for Saturn, outer planets, or Nodes to personal points. Do not drown a reading in wide 6–8° inter-aspects.
2. **Core planetary themes:**
   - **Sun / Moon / ASC–DSC:** recognition, daily rhythm, emotional security, attraction of persona and core identity.
   - **Venus–Mars & Moon–Venus:** desire, affection, tenderness, aesthetic/relational fit.
   - **Mercury contacts:** communication style and whether partners listen or talk past each other.
   - **Saturn to personal planets/angles:** weighs **commitment, loyalty, and shared structure** against **restriction, duty, criticism, or emotional chill**; always check Saturn's natal sect and dignity first.
   - **Jupiter:** warmth, generosity, growth, shared horizons (or overextension).
   - **Outer planets (modern lens, label it):** Uranus (spark/unpredictability), Neptune (idealism/blurring boundaries), Pluto (intensity/power dynamics).
3. **Directional house overlays (`A-to-B` vs `B-to-A`):** read both directions separately. Where B's planets fall in A's houses shows which arenas B activates for A (e.g., B's Venus in A's 7th ≠ A's Venus in B's 12th). Asymmetry explains why two people can experience the same bond very differently.
4. **Cross-chart reception & sect compatibility:**
   - Check if A's personal planet sits in B's planet's domicile or exaltation (especially mutual reception across charts): signals goodwill, accommodation, and constructive help.
   - Compare chart **sect** and Moon/Venus condition in each chart to see whether their underlying emotional styles and needs align or require translation.
5. **Repetition across both directions:** themes repeated in *both* A-to-B and B-to-A (and echoed in each natal 7th house) are the headline dynamics.
6. **Nodes & Vertex (modern):** symbolic sense of pull or familiarity; narrative colour only.

## 3. Traditional relationship factors (per individual)

Before comparing two charts, assess each person's natal relationship capacity: 7th sign, 7th lord (condition, aspect to 7th), occupants of the 7th, Venus/Mars condition, Lot of Eros, and Moon's applications. Mutual aspect or reception between the two charts' 7th lords or ASC lords is a classical sign of agreement. Historical texts often gender significators; state the historical rule if cited and avoid imposing gendered assumptions on modern clients.

## 4. Unknown birth-time protocol

If Partner B's birth time is unknown or unverified, pass `unknown_time_b=True` to `synastry(a, b, unknown_time_b=True)` (or `unknown_time_a=True` if A's time is unknown):
- **Drop** B's ASC, MC, houses, and precise Moon degree (compute Moon range over ±12h if Moon contacts are near the edge).
- Anchor house overlays **in one direction only** (`b_in_a` is kept; `a_in_b` is `None`).
- Limit inter-aspects to **planet-to-planet** contacts (and B's planets to A's angles); explicitly state that B's house overlays, mutual angle ties, and exact Moon-to-angle contacts cannot be assessed.

## 5. Composite and Davison charts

- **Composite (`horoskopos.relationships.composite`):** midpoints of each pair of natal planets/angles, forming a **symbolic chart of the relationship as a third entity** (Sun = shared purpose, Moon = emotional climate, ASC = how the couple presents outwardly, Saturn = durability/limits). Midpoints have **near/far (180°) ambiguity** (check `ambiguous=True` for `175°–180°` natal separations, state whether `midpoint_method="near"` or `"far"` was used, and pass `unknown_time=True` when either birth time is missing), and **do not apply transits to a composite chart naively** as though composite positions were an astronomical event (if a modern reader explores transits to composite points, label it explicitly as symbolic).
- **Davison (`horoskopos.relationships.davison`):** a **real astronomical chart** cast for the midpoint in both **time and great-circle geographic coordinates** between the two births; because it is an actual `Subject` at a real UTC instant, `build_facts()`, `forecast()`, and transits can be calculated on it normally.

## 6. Ethics

- Treat an unconsenting third party's chart respectfully: no claims about infidelity, fertility, mental health, or private motives.
- Frame hard aspects as friction to navigate, soft aspects as ease rather than guarantees.
- If a user appears to be using astrology to justify staying in an unsafe or abusive situation, state clearly that real-world safety and wellbeing always outrank chart interpretations.
