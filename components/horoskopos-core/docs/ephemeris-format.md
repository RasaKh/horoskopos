# HEPH2: compressed DE441

## The file set

Each group has a **lite** file, a **core** file, and **1000-year bolt-on tiles** reaching outward to the limits of its source data. Years are astronomical (year 0 = 1 BC), proleptic Gregorian. Boundaries fall on 1 January 00:00 TDB.

| Group | Source | lite | core | tiles | coverage |
|---|---|---|---|---|---|
| planets: Sun, Moon, Mercury–Pluto, EMB (+ Earth derived) | JPL DE441 | 1500–2500, 4.2 MB | 1000–3000, 8.4 MB | 30 tiles, about 4.2 MB each (126 MB in all) | −13200 to 17191 |
| asteroids: Ceres, Pallas, Juno, Vesta, Iris, Hygiea, Eunomia, Psyche, Euphrosyne, Europa, Cybele, Sylvia, Thisbe, Camilla, Davida, Interamnia | JPL sb441-n16 | 1500–2500, 1.0 MB | 1000–3000, 1.9 MB | 15 tiles, about 1 MB each (17 MB in all) | −7999 to 8999 |
| centaurs: Chiron, Pholus | our N-body integration (from JPL Horizons' current state) | 1500–2500, 0.08 MB | 1000–3000, 0.16 MB | 9 tiles, 0.03–0.08 MB each | Chiron 674–4802, Pholus −3514 to 6074 |

**Tile boundaries:**
- Interior tiles share exactly the same boundaries across every group and body. Each body's slices extend outward past the tile edges.
- Where a source runs out, every body stops within 512 days of the data limit, because edge tiles cap slices at 512 days.
- The reader takes any mix of files or folders, and serves each date from whichever loaded file covers it.

Error budgets:
- **planets:** below Swiss's own maximum deviation from DE441 (see below).
- **asteroids:** 0.01″ at 0.7 AU (about 5 km). JPL's sb441 file itself jumps about 0.3 km at its 32-day record edges, and real orbit uncertainty is far larger.
- **centaurs:** 0.001″ at 7 AU.

Every file is checked against its source (`tools/check_dist.py`: 1,500 random dates in every chunk of every body). The worst case in the current set is 93% of budget; no file exceeds it. Builds stop tightening at 92% of the budget, so the rest is sampling noise.

Rebuilding: `python tools/tiles.py dist planets asteroids centaurs` (needs the JPL source files).

### Centaurs: our own integration

JPL provides Chiron and Pholus only for 1600–2500, so we integrate their orbits ourselves (`tools/integrate_centaurs.py`):

- **Starting point:** JPL Horizons' heliocentric state vectors for 2000, made barycentric with DE441's own Sun position and velocity.
- **Forces:** the Sun, Mercury, Venus, the Earth–Moon barycentre, and the Mars–Pluto systems, using DE441 masses and our own planet files, plus the Sun's post-Newtonian term.
- **Integrator:** RK4 with a 1-day step.

**Step-size check over the whole run (−4000 to 8000).** Half-day and 1-day steps agree to:
- 0.000006″ over 1200–2800
- 0.0075″ or better everywhere in Chiron's stored range from 700 to 4800
- 0.06″ for Pholus out to 6100

They diverge only where chaos takes over anyway.

The deepest encounters are mild:
- Chiron with Saturn: 0.18 AU. That encounter takes about 100 days, which a 1-day step resolves comfortably.
- Pholus: 0.47 AU (Saturn) and 0.62 AU (Neptune).

**Against JPL over 1600–2500 (geocentric):**
- Chiron: within 0.015″ over 1900–2100, and 0.07″ over the whole window.
- Pholus: within 0.03″ over 1900–2100, and 0.10″ over the whole window.

An earlier run took the Sun's starting velocity by differencing our compressed Sun instead of from DE441. It was 5× worse for Chiron (0.37″).

**Where each orbit stays predictable:**
- **Method:** six clones start 10 km off the real orbit, and we track their spread.
- **Chiron:** stays within 1′ from 722 to 4096 and within 1° from 674 to 4802. That independently reproduces Swiss's documented Chiron limit of 675–4650.
- **Pholus:** within 1′ from −2804 to 5410, and within 1° from −3514 to 6074.
- **What the files cover:** each body is stored over its 1° range. The 1′ range is recorded in its header entry as `precise_span`.
- **Gaps:** files beyond a body's range simply omit it.

These limits measure dynamical sensitivity to a 10 km position offset. They are not a full error budget: they leave out velocity uncertainty and Chiron's cometary activity, which no gravitational model includes. Treat them as upper bounds on how far the orbit can be trusted.

**Against Swiss 2.10.03 at random dates:**
- **Chiron:** median 0.2–0.7″ over 1200–2500 (max 4″). It diverges after 2500, reaching arcminutes and then degrees by the 4400s as it approaches the predictability limit.
- **Pholus:** median about 1″ over 1900–2100 (max 24″) and about 9″ elsewhere in 1200–4000. Swiss's Pholus orbit is older than JPL's current one, which ours starts from.

## Header specification (HEPH2)

**Framing:**
- The file starts with `b"HEPH"`.
- Next comes a 32-bit little-endian header length (1 to 64 MiB), then the header as UTF-8 JSON, then the bodies' compressed data.
- The header must be strict JSON:
  - UTF-8, with no byte-order mark.
  - No NaN or Infinity.
  - No duplicate keys, and at most 4,096 keys per object.
  - Nesting no deeper than 512.

Both readers enforce identical rules (`_heph.parse_header_json` / `validate_header`, and `heph.c`).

| Level | Required | Optional |
|---|---|---|
| top | `format` = `"HEPH2"`, `grid0` (number), `span` [start, end], `bodies` (1–4,096) | `constants` {name: positive number} (EMRAT only in planet files; AU, CLIGHT, GMS in all), `group`, `kind`, `years`, `source`, `scale`, `timescale`, `frame`, `unit` |
| body | `name` (`[A-Za-z0-9_.-]{1,31}`, not "earth" or "ssb"), `id` (int), `frame` (ssb, geo, helio or elem), `n` (0–255), `nchan` (3, or 6 for elem), `L` > 0, `q` > 0, `delta` (bool), `chunks` (1–4,096 chunk objects) | `span`, `precise_span`, `usable_span`, `tol_km`, `max_err_km` |
| chunk | `i0` (abs ≤ 10⁹), `nslices` (1–10⁹), `offset`, `nbytes` (≥ 1, inside the file), `span` [start, end] | `crc32`, `raw_len` (between count and 10×count) |
| elem body | additionally `mu` > 0, `t0`, `L0`, `nmot`, `scale` (6 non-zero numbers) | |

**Consistency rules:**
- A chunk may decode to at most 512 MiB of coefficients.
- A body's `span` lies inside the file's span, and each chunk's `span` lies inside its parent body's span and inside its own slices, [grid0 + i0·L, grid0 + (i0 + nslices)·L], so readers never extrapolate a polynomial.
- Files loaded together must agree on EMRAT.

**Integrity fields:**
- `crc32`: zlib CRC-32 of the compressed data, checked before decompression.
- `raw_len`: the decompressed length, which must match exactly.

Both are emitted by the builder and verified whenever present.

**Velocities:** readers difference two positions 2h apart, both evaluated with the slices that cover the requested date. The result is the derivative of one smooth polynomial. At Ceres's slice edges, for example, the worst velocity error falls from 1.3×10⁻³ (two-slice difference) to 4×10⁻⁶ of its speed. It also works at the very edge of coverage.

## HEPH2: chunked bodies

Every body entry carries a non-empty `chunks` list. Each chunk is a run of whole slices, with its own `i0`, `nslices`, `offset`, `nbytes`, `span`, and optional `crc32` and `raw_len`. Everything else about the body (`frame`, `L`, `n`, `q`, `delta`, elements constants) is shared.

Why: each chunk is decoded lazily on first touch, so heavy bodies (such as the Moon in core files) touch about 4 MiB of coefficients for a query era instead of 20.

Rules, enforced identically by the Python and C readers:
- A body must not carry flat segment keys (`i0`, `nslices`, `offset`, `nbytes`, `crc32`, `raw_len`) of its own.
- Chunks are ascending and must not overlap. Each chunk's span lies inside the body's span and inside its own slices.
- At most 4,096 chunks per body and 16,384 segments per file. Each chunk obeys the 512 MiB decoded limit.
- Where several files or chunks cover the same date, routing prefers earliest parent body start, widest parent span (core beats lite), file order, then chunk order.
- Velocities are still the derivative of one polynomial, evaluated with the slices covering the requested date, so there is no spike at a chunk edge.

The builder (`tools/build_ephem.py`) splits any body whose decoded size exceeds 4 MiB (`CHUNK_BYTES`) into multiple chunks (2 to 5 chunks for the Moon and Mercury in planets files), and stores smaller bodies as a 1-element `chunks` list. Cost: delta coding and the LZMA2 dictionary restart per chunk, so multi-chunk files are about 0.3% larger. Every chunk is decoded again after encoding and compared with its input.

`tools/rechunk.py OUTDIR FILES...` rewrites `.heph` files under `CHUNK_BYTES` without refitting; it checks that every coefficient integer is identical afterwards.

Source: JPL DE441 SPK (public domain). The format, compressor and reader are written from
published mathematics only (Chebyshev approximation; Broucke & Cefola equinoctial
elements). No Swiss Ephemeris source code was consulted. Swiss is used only as an external
reference to compare results against.

## What is stored

| Body | Stored as | Why |
|---|---|---|
| Moon | geocentric position | Earth is derived as −Moon/(1+EMRAT) from the Earth–Moon barycentre (EMB), so it is never stored |
| EMB, Sun, Venus, Mars–Pluto | barycentric position | measured as the cheapest option |
| Mercury | heliocentric equinoctial elements (a, h, k, p, q, λ − mean motion) | half the size of storing positions; Sun stored tighter to compensate |

Each channel is a Chebyshev series per fixed slice, on a grid anchored at JD 2440400.5.
- The slice length is chosen per body by measuring the actual compressed size.
- Coefficients are quantized to integers with one quantum per body, then coded column-wise with zigzag varint and LZMA2.

Every slice is checked against DE441 at 143 points before it is accepted.

## Error budget

The budget is set as a geocentric angle, using each body's closest approach to Earth.
- Moon 0.0009″; EMB 0.0002″; Sun 0.0002″ (at Mercury's distance)
- Mercury 0.0006″; every other body 0.0007″

The aim is to stay below Swiss Ephemeris's own maximum deviation from DE441.

## Results

Files:
- `de441_1200_5400.heph` (DE441 parts 1 and 2): **17.5 MB**. The Moon takes 11.3 MB.
- `de441_1969_5400.heph`: 14.3 MB.

Over the same 1200–4800 range, Swiss's Moon and planet files total 10.8 MB, against about 15 MB here.

Maximum geocentric error at 200,000 random dates, compared with Swiss Ephemeris 2.10.03's error against DE441 (1500 dates, 1969–4800):

| Body | HEPH2 vs DE441 | Swiss vs DE441 |
|---|---|---|
| Moon | 0.00057″ | 0.00158″ |
| Sun | 0.00011″ | 0.00208″ |
| Mercury | 0.00037″ | 0.00287″ |
| Venus | 0.00048″ | 0.00711″ |
| Mars | 0.00040″ | 0.00415″ |
| Jupiter | 0.00057″ | 0.00103″ |
| Saturn | 0.00045″ | 0.00158″ |
| Uranus | 0.00051″ | 0.00078″ |
| Neptune | 0.00059″ | 0.00060″ |
| Pluto | 0.00050″ | 0.00087″ |

JPL's testpo.441 check (1200–5400 file): all 21,732 position test points in range fall within the per-body budgets (worst case uses 76% of the budget). Across the 1969 boundary between the two DE441 parts, the largest error is 0.0004″.

## Apparent positions (`horoskopos_core.apparent`)

The pipeline, built on ERFA:
1. TT→TDB
2. light-time
3. solar light deflection
4. relativistic aberration
5. frame bias, plus precession and IAU 2000A nutation
6. rotation into the ecliptic of date

Precession and obliquity (`precession=`):

| Model | What it is | Use it for |
|---|---|---|
| `"vondrak"` (default) | Vondrák 2011 long-term precession with that model's own mean obliquity (the angle between its equator and ecliptic poles) | Every date. It is self-consistent over ±200,000 years. At −13000 and 17000 the Sun's apparent ecliptic latitude stays within about 8″ (it should be ≈ 0). |
| `"swiss"` | Vondrák precession with the IAU 2006 polynomial obliquity | Matching Swiss output, which it does to about 0.005″ in longitude over 1200–4800. Outside roughly 0–5000 the polynomial drifts away from the true obliquity: the Sun then shows false latitudes up to 1,700″ (0.47°) at −13000. |
| `"iau2006"` | IAU 2006 precession and obliquity | Dates near J2000. It drifts by up to 2.5″ from Swiss by 4800. |

Nutation series (IAU 2000A, or 2000B with up to 0.5″ drift) carry time-dependent terms fitted to modern data. Over ±15,000 years they are extrapolations, good to a few arcseconds.

**Agreement with Swiss 2.10.03** (`precession="swiss"`), longitude and latitude at 3,000 random dates:
- **1800–2200:** within 0.003″ for all bodies except Venus (0.007″) and Mercury (0.009″ in longitude, 0.023″ in latitude). The Mercury figures come from a date when it sat behind the Sun.
- **1200–4800:** longitude within about 0.015″, latitude within 0.07″ (precession-model detail at distant dates).
- **Behind the solar disk** (elongation below about 0.3°): the light-deflection treatment differs by up to 0.6″. Light deflection has no physical meaning there.

**Speeds** agree with Swiss to 10⁻⁵ °/day. The exception is the Moon at about 10⁻⁴ °/day, the same at any step size; our positions match DE441 to 0.0006″. `longitude_speed()` evaluates both points with the slices covering the requested date, so speeds are smooth across slice and tile boundaries.

## Build

    python tools/tiles.py dist planets asteroids centaurs      # the whole file set (needs the JPL kernels)
    python tools/build_ephem.py OUT.heph JD_START JD_END de441_part-2.bsp [--scale S]   # one planets file
    python tools/check_dist.py dist                            # every segment against its source

`--scale 10` loosens every budget tenfold, which is still about 0.007″. That gives about 25% smaller files.
