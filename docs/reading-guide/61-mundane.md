# 61 · Mundane astrology

Covers world events, countries, cities, and markets. Use with `00-core.md` and `01-significations.md`. Mundane astrology is the most
speculative branch of the tradition; frame every observation as **symbolic cultural or
historical commentary**, never as forecasts of disasters, wars, elections, or markets.

## 1. Computed vs uncomputed in `horoskopos`

- **Built in:**
  - `Subject(...)` at any chosen epoch and capital coordinates;
  - `horoskopos_core.eclipses.find_eclipses(eph, jd_ut_start, jd_ut_end)` returning `Eclipse` records (`kind`, `etype`, `jd_ut`, `jd_tt`, `gamma`, `magnitude`, `penumbral_magnitude`);
  - `horoskopos.lunations.lunations(subject, start, end, location=...)` for new moons, full moons, and eclipse contacts against a capital ingress or national chart.
- **NOT built in:** **geographic eclipse visibility paths/contours** and **automated exact cardinal ingress timestamp finders**. Compute exact Sun ingress timestamps (`0°` Aries/Cancer/Libra/Capricorn) with a small script searching `Subject.positions()["Sun"].lon` before casting the ingress `Subject`; never invent visibility paths or uncomputed ingress times.

## 2. Core mundane techniques

### Cardinal ingresses (Aries ingress & seasonal quarters)
Cast for the moment the Sun enters `0°00' Aries` at the nation's capital (whole-sign or quadrant houses; state which). Under traditional mundane doctrine, the **modality of the Aries ingress Ascendant** sets the chart's span of validity:
- A **fixed** sign rising (Taurus, Leo, Scorpio, Aquarius) governs the **full year** until the next Aries ingress.
- A **mutable** sign rising (Gemini, Virgo, Sagittarius, Pisces) governs **6 months** (cast the **Libra ingress** for the second half-year).
- A **cardinal** sign rising (Aries, Cancer, Libra, Capricorn) governs **3 months** (cast **all four cardinal ingresses**: Aries, Cancer, Libra, Capricorn).

### Mundane house significations

| House | Mundane topics |
|---|---|
| 1st | the people/populace as a whole, public mood, national vitality |
| 2nd | national treasury, currency, banking, taxation, material reserves |
| 3rd | transport, telecommunications, media, neighbouring countries |
| 4th | land, agriculture, weather/earth, housing, political opposition to the executive |
| 5th | arts, culture, youth, sport, speculation, diplomatic envoys |
| 6th | public health, civil service, labour force, armed forces/police rank-and-file |
| 7th | treaties, alliances, foreign affairs, open rivals or foreign conflict |
| 8th | public debt, sovereign bonds, mortality statistics, shared finances with foreign powers |
| 9th | judiciary/courts, higher education, religion, long-distance trade/shipping |
| 10th | head of state, executive government in power, national reputation |
| 11th | parliament/legislature, allies, national policy aims |
| 12th | prisons, hospitals, intelligence/secret services, behind-the-scenes opposition |

### Eclipses
Note the eclipse's **sign**, **decan** (10° face, traditional mundane theme), **degree**, and **type** (`total`, `annular`, `hybrid`, `partial`, or lunar), plus whether it falls on or aspects the angles or luminaries of a capital ingress or national chart. Traditional mundane work watches **later transit triggers**, especially Mars or Saturn crossing or squaring the eclipse degree over the following months.

### Jupiter–Saturn Great Conjunctions & Great Mutations
- **Great Conjunctions (~20 years):** mark generational socio-political and economic themes via the conjunction's sign and capital-chart house.
- **Great Mutation (~200 years):** occurs when the ~20-year conjunction series shifts from one element triplicity to another (e.g., Earth `1802–2020` moving into Air at `0°29' Aquarius` in Dec 2020), symbolising long-wave shifts in collective priorities rather than single-day shocks.
- **Outer-planet cycles** (e.g., Saturn–Pluto, Uranus–Pluto) and **lunations / stations** add modern era or monthly commentary when explicitly labelled.

### Foundation / independence charts
Treat national, city, or corporate charts like natal charts for transits and progressions; **always disclose data uncertainty**, as states often have multiple competing historical timestamps (proclamation vs signing vs midnight independence).

## 3. Strict cautions

- **Never predict** wars, attacks, disasters, leader deaths, election winners, or financial/market moves. Offer symbolic themes and historical analogies only.
- Keep political/electoral commentary neutral and grounded in factual context.
