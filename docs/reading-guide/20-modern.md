# 20 · Modern psychological and evolutionary module

Use with `00-core.md` and `01-significations.md`. Frame: quadrant houses from
`modern.quadrant_houses` (Placidus default `"P"`, or Koch/Porphyry), ten planets,
Chiron, Nodes, Lilith, and asteroids, modern orbs (`modern.aspects_modern_orbs`), and
modern co-rulers (Pluto/Scorpio, Uranus/Aquarius, Neptune/Pisces). Influences:
Rudhyar, Liz Greene, Stephen Arroyo, Robert Hand, Steven Forrest, Jeffrey Wolf Green
(paraphrased).

## 1. Computed vs uncomputed in `horoskopos`

- **Computed:**
  - `Sun`–`Pluto`, `Chiron`, `North Node`/`South Node` (`node="true"` or `"mean"`), `Lilith` in **3 modes** (`lilith="mean"`, `"true"`, or `"interpolated"`), plus minor bodies `Ceres`, `Pallas`, `Juno`, `Vesta`, and `Pholus` via `Subject.positions()`;
  - `declination` and `out_of_bounds` (`|dec| > 23.44°`, e.g., in `Traditional.placements()` or `Subject.positions()`);
  - `modern.quadrant_houses`, `modern.aspects_modern_orbs` (Ptolemaic `0°, 60°, 90°, 120°, 180°`), `balance` (element/modality counts), `lunation` phase, and `progressed_lunation`.
- **NOT auto-computed:** named **aspect patterns** (Grand Trine, T-Square, Grand Cross, Yod, Kite, Mystic Rectangle, planetary **stelliums**), **Marc Edmund Jones chart shapes** (bundle, bowl, bucket, locomotive, seesaw, splash, splay), **intercepted signs**, and **quincunxes (`150°`)**. Never announce an aspect pattern, chart shape, interception, or quincunx unless you have **explicitly verified** every involved planet's longitude, aspect, or house cusp from the computed numbers.

## 2. Principles

- Charts describe **psychological dynamics and developmental potentials**, never fixed fate. Use reflective phrasing (*"a central tension here is..."*, *"this tendency can express as..."*).
- Every placement has both a constructive and a shadow expression; name both.
- **Grammar:** signs = style (*how*), planets = drives (*what*), houses = life arenas (*where*), aspects = how drives negotiate with one another.

## 3. Interpretive order

1. **Big Three:** Sun (core identity, vitality), Moon (emotional needs, safety), and ASC (persona, orientation to life), along with their elements and relationship.
2. **Chart ruler** (modern ruler of the ASC sign) and its house/aspects.
3. **Angular planets** (within ~8° of ASC, MC, DSC, IC): the most visible energies.
4. **Tight aspects to luminaries and personal planets (`≤ 3°`)**, especially from Saturn, Uranus, Neptune, Pluto, or Chiron.
5. **Element & modality balance (`balance`)** and hemisphere/quadrant emphasis (east self-directed vs west relational; above public vs below private).
6. **Verified configurations** (if checked from positions/aspects: e.g., 3+ planets co-present in a sign/house = stellium, T-square, grand trine, etc.) and **out-of-bounds** planets (`|dec| > 23.44°`, outside the ecliptic's conventional declination bounds).
7. **Nodes**, **Chiron**, **Lilith**, and requested asteroids (`Ceres`, `Pallas`, `Juno`, `Vesta`, `Pholus`).

## 4. Aspect patterns & chart shapes (verify before citing)

| Pattern | Defining geometry (verify in data) | Psychological reading |
|---|---|---|
| Grand trine | Three planets ~120° apart, same element | Natural ease and talent; risk of inertia/complacency |
| T-square | Opposition + both square a third (apex) | Productive friction; apex planet acts as release valve |
| Grand cross | Two oppositions squaring each other | High tension across four poles; requires integration |
| Yod (Finger of God) | Sextile + two quincunxes (`150°`) to an apex | Persistent adjustment around a sensitive apex (verify 150° manually) |
| Kite | Grand trine + opposition to one point | Flowing talent given clear focus and direction |
| Mystic rectangle | Two oppositions linked by trines & sextiles | Dynamic polarity softened by creative outlets |
| Stellium | 3+ planets concentrated in one sign or house | Intense specialisation and focal theme |

If citing **Marc Edmund Jones chart shapes** (bundle ~120°, bowl ~180°, bucket with singleton handle, locomotive ~240°, seesaw, splash, splay), verify the actual arc distribution across longitudes first.

## 5. Outer planets & Chiron

Outer planets are generational by sign; they become **personal** when within ~5–8° of an angle, in tight aspect (`≤ 3–5°`) to a luminary or chart ruler, or ruling the ASC/MC by modern co-rulership:
- **Uranus (~84-year cycle):** individuation, awakening, restlessness, breaking stale patterns; transit milestones include **Uranus square (~21)**, **Uranus opposition (~40–42)**, and **Uranus return (~84)**.
- **Neptune (~165-year cycle):** imagination, compassion, idealism, porous boundaries, disillusionment/re-enchantment; key generational transit is **Neptune square (~40–42)**.
- **Pluto (~248-year cycle):** intensity, depth psychology, power reckoning, crisis and renewal; **Pluto square** age varies widely (~36–60) by orbital speed. Frame all outer-planet transits as multi-year developmental processes, never sudden disasters.
- **Chiron (~50-year orbit):** the "wounded healer"—a core area of sensitivity, perceived inadequacy, or chronic learning that can mature into empathy, mentoring, and hard-won wisdom; read by sign, house, tight aspects to Sun/Moon/angles, and **Chiron return (~50)** without fatalism.

## 6. Retrogrades and lunation cycles

- **Retrograde personal planets:** internalised, reflective, or non-linear expression; topics revisited before outward fluency.
- **Intercepted signs** (quadrant houses only): a sign enclosed wholly inside a house with no cusp on it; themes may feel harder to access early in life. Only mention after checking the computed `houses` cusps.
- **Natal lunation phase (`lunation.phase`, Rudhyar's 8-fold cycle):** New (instinctive start), Crescent (struggle to emerge), First Quarter (crisis in action), Gibbous (refinement), Full (awareness, relational mirroring), Disseminating (sharing), Last Quarter (crisis in consciousness), Balsamic (release, distillation).
- **Progressed lunation (`progressed_lunation`, ~29.5-year secondary-progressed Sun–Moon cycle):** marks broad **life-chapter arcs**—Progressed New Moon (quiet ending and new 29.5-year seed), First Quarter (~7 years in: decisive action), Progressed Full Moon (~15 years in: visibility, culmination, relationship mirror), Last Quarter (~22 years in: re-evaluation), Balsamic (closure before the next seed). Use as developmental background, never event prediction.

## 7. Evolutionary astrology (label explicitly)

- **South Node:** familiar habits, ingrained strategies, comfortable default.
- **North Node:** unfamiliar growth edge and balancing direction.
- Read node signs, houses, rulers, and planets squaring the nodes ("skipped steps"). Pluto's sign/house = deep emotional compulsion; its **polarity point** (opposite degree) = evolutionary balance. Present this strictly as a symbolic narrative lens, never as literal past-life fact.

## 8. Psychological significators & modern pitfalls

| Topic | Look at |
|---|---|
| Self-image, vitality | Sun, ASC, chart ruler, 1st |
| Emotional needs, home | Moon, 4th, IC, Cancer emphasis |
| Thinking, learning | Mercury, 3rd, 9th, air emphasis |
| Love style, values | Venus, 5th, 7th, Taurus/Libra emphasis |
| Desire, anger, sexuality | Mars, Pluto, 8th |
| Growth, meaning | Jupiter, 9th |
| Fear, boundaries, mastery | Saturn, 10th, Capricorn emphasis |
| Change, autonomy | Uranus, 11th |
| Ideals, spirituality, blur | Neptune, 12th |
| Core sensitivity & healing | Chiron |

Avoid Sun-sign generalities, flattering omission of hard aspects, fatalistic outer-planet predictions (*"Pluto will destroy..."*), or citing unverified patterns/interceptions/quincunxes.
