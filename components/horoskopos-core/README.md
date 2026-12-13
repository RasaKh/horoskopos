# horoskopos-core

The clean-room astronomy and Vedic astrology core of Horoskopos, built on JPL DE441. No Swiss Ephemeris code or data is used; Swiss appears only as an external reference in tests.

- **`horoskopos_core.ephem`**: reader for `.heph` files (HEPH2), our own compressed form of JPL DE441 and JPL small-body data (public domain). Planets are kept within 0.0007″ of DE441.
- **`horoskopos_core.apparent`**: apparent geocentric ecliptic and equatorial positions on ERFA (BSD): light-time, solar deflection, aberration, precession and nutation (`vondrak`, `swiss`, `iau2006`), plus `apparent_star()` and `ayanamsa="spica"` (true Chitra Paksha).
- **`horoskopos_core.vedic`**: ported from [`northtara/jyotishganit`](https://github.com/northtara/jyotishganit) (MIT, Copyright (c) 2024 NorthTara Research; licence kept in `horoskopos_core/vedic/LICENSE`) and rewired onto the `.heph` files and ERFA. No Skyfield, no pandas, no downloads. D1–D60 divisional charts, panchanga, shadbala, vimshopaka, ishta/kashta, bhava bala, ashtakavarga, Vimshottari dashas, dignities, graha drishti, JSON-LD export.
- **`c/`**: `libheph`, a C11 reader (0.2–1.5 µs per position) tested under AddressSanitizer, UBSan, ThreadSanitizer, Valgrind and fuzzing. See `c/README.md`.
- **`tools/`**: the compressor and its checks. They need the DE441 SPK files and `jplephem`.
- **`dist/`**: the data files (about 144 MB, 60 files).
- **`docs/ephemeris-format.md`**: the format, accuracy tables and known differences.

## Data

Modular files per group (planets, asteroids, centaurs): one lite file (1500–2500), one core file (1000–3000), and 1,000-year bolt-on tiles out to the limits of the source data (planets −13200 to 17191). Load any combination; each date is served by whichever loaded file covers it.

## Quick start

```python
from datetime import datetime, timedelta, timezone
from horoskopos_core import Ephemeris, apparent, vedic

with Ephemeris("dist/") as eph:
    pos, vel = eph.state("mars", 2451545.0)                       # km, km/day, ICRF
    sun = apparent.apparent(eph, "sun", 2451545.0)                # TT Julian date
    sun_sid = apparent.apparent(eph, "sun", 2451545.0, ayanamsa="spica")
    eph.coverage("ceres")                                         # [(jd_start, jd_end)]

    ist = timezone(timedelta(hours=5, minutes=30))
    chart = vedic.calculate_birth_chart(
        eph, birth_date=datetime(1996, 7, 4, 9, 10, tzinfo=ist),
        latitude=18.404, longitude=75.195, location_name="Karmala", name="Example")
    payload = vedic.get_birth_chart_json_string(chart)
```

## Layout, tests, C

    horoskopos_core/   the package (flat layout; install with `pip install -e .`)
    c/                 libheph:  make -C c  (needs liblzma)
    tools/             tiles.py, build_ephem.py, rechunk.py, check_dist.py, integrate_centaurs.py, ...
    tests/             pytest; HEPH_DIST=dist (default) points at the data files
    data/de441/        JPL's DE441 header, comments and test points
    dist/              .heph files

Still to come: ΔT (UT→TT), lunar nodes and Lilith, fixed stars, house systems and further ayanamsas.

## License

Original `horoskopos-core` code is licensed under **PolyForm Noncommercial 1.0.0** (see `../../LICENSE`); commercial licenses are available from the author. Third-party MIT-licensed components are listed in `../../THIRD_PARTY_NOTICES.md`: `horoskopos_core.vedic` (derived from `northtara/jyotishganit`, MIT License, Copyright (c) 2024 NorthTara Research; license in `horoskopos_core/vedic/LICENSE`) and `c/third_party/jsmn.h` (MIT License, Copyright (c) 2010 Serge Zaitsev). Ephemeris data: JPL DE441 and sb441-n16 (public domain); centaur orbits are our own integration.
