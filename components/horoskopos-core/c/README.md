# heph: C reader for .heph files

A C11 library, `libheph`, that reads Horoskopos ephemeris files (HEPH2): any mix of lite, core and tile files for planets, asteroids and centaurs. Positions are geometric, in km, on ICRF axes. Times are TDB Julian dates. Results agree with the Python reader to about 3×10⁻¹⁵ relative in position and 10⁻⁸ in velocity.

```c
#include "heph.h"
heph_set *s;
char bad[512];
if (heph_open_dir("dist", &s, bad, sizeof bad) != HEPH_OK) { /* heph_strerror(), bad = failing file */ }
double p[3], v[3], au;
heph_position(s, "mars", 2451545.0, "earth", p);      /* km                     */
heph_state(s, "chiron", 2451545.0, "sun", p, v);      /* km, km/day             */
heph_constant(s, "AU", &au);
heph_close(s);
```

Build with `make`, which produces `libheph.a`, the `heph_query` CLI and `bench`. Link with `-llzma -lm -pthread`. Requirements: POSIX.1-2008 (`pread`, `uselocale`, `opendir`) and liblzma (public domain/0BSD); only liblzma's decoder is needed. The JSON header is tokenized with vendored [jsmn](https://github.com/zserge/jsmn) (MIT) after a strict validation pass.

Speed: 0.2–1.2 µs per geocentric position (Moon 0.2, Mercury 1.2). Opening reads only headers (about 1 ms for 80 files). Decoding happens lazily per body, or all at once with `heph_preload`.

## API notes

- `heph_state`: the velocity is the derivative of one smooth polynomial. Both difference points are evaluated with the slices covering the requested date, so there are no spikes at slice or tile boundaries and it works up to the very edge of coverage.
- `heph_coverage_intervals`: coverage as gap-aware intervals. `heph_coverage` gives first and last only. "earth" coverage is the overlap of the Earth–Moon barycentre's and the Moon's.
- `heph_constant`: values from the headers (EMRAT, AU, CLIGHT, GMS).
- `heph_reliable_span`: the predictability limits recorded for chaos-limited centaurs.
- Body names "earth" and "ssb" are reserved. Names use only `[A-Za-z0-9_.-]`, up to 31 characters.
- A loaded file keeps one read-only descriptor only while it still has bodies to decode, so replacing or deleting a file after opening cannot make the set read the wrong bytes. Descriptors are released:
  - immediately, for files entirely shadowed by other loaded files;
  - as soon as every body a file can serve has been decoded;
  - at `heph_close`.

  On the full 60-file set: 57 descriptors are held after opening, and 0 after `heph_preload`.
- HEPH2 chunks decode lazily, one chunk at a time, so a query touches only the era it needs. A corrupt chunk fails only the dates it covers (`HEPH_E_CORRUPT`); other eras of the same body keep working. Where files overlap, routing prefers earliest parent body start, widest parent span (core beats lite), file order, then chunk order.
- The Moon relative to "earth" needs only the Moon. Everything else involving the Earth needs the Earth–Moon barycentre, the Moon and EMRAT.

## Memory and robustness

- **Sizes:**
  - Every count and size read from a file is range-checked, all size arithmetic is overflow-checked, and every byte range is checked against the file length.
  - No body may decode to more than 512 MiB, so a crafted header cannot trigger a decompression bomb or the OOM killer.
  - Headers are limited to 64 MiB, degree to 255, slice counts to 10⁹, and objects to 4,096 keys.
- **Header parsing:** headers must be strict JSON:
  - full grammar, strict UTF-8, no control characters in strings, valid escapes;
  - nesting ≤ 512 containers;
  - keys ≤ 256 bytes, no duplicate keys.

  Every number in the header must be at most 63 characters and convert to a finite double that neither overflows nor underflows: no subnormals, and no non-zero literal that rounds to 0. Numbers are converted in the C locale (`LC_NUMERIC`, per-thread `uselocale`), whatever locale the host program uses. The Python reader enforces identical rules, and the fuzzer checks that both accept exactly the same files.
- **Work bounds on hostile headers:** subtree ends are precomputed in one pass, so skipping JSON is O(1). Duplicate keys are found by sorting each object's keys, which is O(K log K), with keys ≤ 256 bytes.
- **Constants:** at most 32 per file, names 1–15 bytes. Every constant shared by several loaded files must agree, not only EMRAT.
- **Body data:**
  - It is CRC-32 verified before decompression, and the decompressed length must match exactly.
  - The integer stream must be consumed exactly. Varints are limited to 64 bits, and delta sums are overflow-checked.
  - Every coefficient and result must be finite.
  - A body's declared coverage must lie inside its Chebyshev slices, so polynomials are never extrapolated.
- **Orbital elements:** require a > 0 and e < 1. The mean longitude is reduced modulo 2π. Newton iteration requires a positive derivative at every step and must converge (|ΔF| < 10⁻¹⁴) within 30 iterations; otherwise the result is `HEPH_E_CORRUPT`.
- **Extrapolation allowance:** anchored evaluation may step past a slice edge by exactly 2|jd − anchor|/L (plus rounding). This replaces a fixed allowance that would have rejected valid files with very short slices. Positions and velocities must be finite.
- **Cleanup:** every function that acquires resources releases them on a single cleanup path. `heph_open*` leaves `*out == NULL` and leaks nothing on failure.
- **Recursion:** none on untrusted input. Frame resolution has a fixed depth limit.
- **Threads:**
  - Decoding is serialized per file.
  - Decoded arrays are published with release stores and read lock-free with acquire loads, and are never modified or freed before `heph_close`.
  - Corrupt bodies are flagged once ("sticky") and then report `HEPH_E_CORRUPT` consistently.
- **Folder loading:** `heph_open_dir` loads only regular files, skipping subdirectories and broken links, and reports which file failed.

## Verification (`tests/`)

| Check | Result |
|---|---|
| `crosscheck.py`: C vs Python positions and velocities, 30 bodies, ~88,600 states sampled inside each coverage interval (and 17,800 under the ASan+UBSan build) | position ≤ 5 mm (3×10⁻¹⁵ relative), velocity ≤ 9×10⁻⁹ relative |
| `test_threads.c`: 16 threads released by a barrier onto fresh sets, mixing position, state and preload, 5 rounds; then 3 rounds that include a file with a corrupt Moon chunk; under ASan and under ThreadSanitizer | identical results; consistent `HEPH_E_CORRUPT` on the corrupt chunk; no races |
| Valgrind `--leak-check=full --show-leak-kinds=all` on all 60 files, and on a file with one corrupt chunk (the other chunks still answer) | 0 errors, 0 leaks |
| `fuzz.py`: 900 mutants (20 mutation types, including HEPH2 chunk-list attacks and per-chunk field corruption) under ASan+UBSan, also run through the Python reader; 5,450 across all rounds | 0 crashes or hangs, 0 unexpected Python exceptions, 0 C/Python accept/reject mismatches |
| gcc and clang with `-Wall -Wextra -Wpedantic -Wconversion -Wshadow -Wcast-qual -Wvla -Wnull-dereference -Werror` | clean |

The fuzzer's mutations:
- **Header:** byte flips, absurd field values, size fields that look legal but would decode to gigabytes, broken header lengths, malformed or huge JSON, duplicate bodies.
- **File:** truncation, trailing junk.
- **Deep:** corrupted varints (overlong, truncated, extra bytes) and absurd decoded values, re-signed with valid LZMA2, CRC and length so they reach the decoders and maths rather than stopping at the checksum.
- **HEPH2 chunks:** swapped, duplicated, overlapping and gapped chunks, spans outside the body, empty and oversized chunk lists, missing `chunks` (flat bodies), chunks alongside flat fields, rejected `"HEPH1"` format headers, non-object chunks, and corrupt single fields of one chunk.
- **Rule edges:** raw number literals json.dumps never writes (underflowing, subnormal, overlong, out of range), slice bounds overflowing to infinity, keys around the 256-byte limit, and constants that conflict with the companion files.
