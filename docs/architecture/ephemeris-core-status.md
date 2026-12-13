# Ephemeris core status and clean-room architecture

Status: 2026-12-13 (PolyForm-Noncommercial-1.0.0 licensing; all AGPL code and dependencies removed)

## Current architecture

Original code in `horoskopos` and `horoskopos_core` is licensed under **PolyForm Noncommercial 1.0.0** (with third-party MIT notices for `horoskopos_core.vedic` and `jsmn` in `THIRD_PARTY_NOTICES.md`) and runs natively on the clean-room DE441/`HEPH2` + ERFA engine with zero AGPL code, zero Swiss Ephemeris (`_swe`), and zero vendored legacy engines (`_vendor`).

- `horoskopos_core` provides:
  - `horoskopos_core.Ephemeris` (HEPH2 reader over JPL DE441 planetary and small-body tiles)
  - `horoskopos_core.time` (`julday`, `revjul`, IERS/USNO + Espenak–Meeus `delta_t`, `ut_to_tt`, `tt_to_ut`, `gast_rad`, `obliquity_rad`)
  - `horoskopos_core.apparent` (`apparent`, `longitude_speed`, `apparent_star`, geocentric/topocentric/heliocentric/barycentric perspectives, apparent/astrometric/true modes, `"vondrak"` / `"swiss"` / `"iau2006"` precession)
  - `horoskopos_core.lunar` (`true_node`, `mean_node`, `mean_apogee`, `true_apogee`, `interpolated_apogee`)
  - `horoskopos_core.houses` (`HOUSE_SYSTEMS` for all 26 systems, `houses`, `angles`, `PolarHousesError`, direction-aware `house_index` and `houses_reversed`)
  - `horoskopos_core.stars` (40 traditional fixed stars + 3 ayanamsa anchors via `star_position`)
  - `horoskopos_core.eclipses` (`find_eclipses`, `classify_solar_eclipse`, `classify_lunar_eclipse`)
  - `horoskopos_core.ayanamsa` (23 published ayanamsas including `LAHIRI`, `FAGAN_BRADLEY`, `RAMAN`, `KRISHNAMURTI`, `TRUE_CITRA`)
  - `horoskopos_core.vedic` (built-in MIT Vedic engine: D1–D60 divisional charts, panchanga, shadbala, ashtakavarga, Vimshottari dashas)
- First-party `horoskopos` modules:
  - `horoskopos.subject` (`Subject`, `Settings`, `Position`, `PolarHousesError`, `HOUSE_SYSTEMS`)
  - `horoskopos._houses` (direction-aware `house_index` delegating to `horoskopos_core.houses`)
  - `horoskopos.traditional` (`Traditional` doctrine, aspect modes, dignities, sect, solar phase, Hermetic lots, receptions, dispositors, testimonies)
  - `horoskopos.timelords` (clean-room Valens Zodiacal Releasing L1–L4 and Abu Ma'shar Firdaria)
  - `horoskopos.facts` (LLM-ready Markdown/JSON chart fact sheet with birth-time sensitivity, fixed stars, midpoints, and time lords)
  - `horoskopos.forecast` (unified ranked timeline across profections, firdaria, releasing, transits, stations, ingresses, eclipses, returns, progressions, solar arc, and lunations)
  - `horoskopos.lunations` (lunation finder, natal contacts, lunation charts, phase returns, progressed lunation)
  - `horoskopos.capabilities` (registry of native capabilities across `horoskopos` and `horoskopos_core`)
- Runtime dependencies in `pyproject.toml` are solely `numpy>=1.24`, `pyerfa>=2.0.1`, and `tzdata>=2025.2`.

## Legacy AGPL removal

Prior to this final step, all clean-room engines were black-box cross-validated against Swiss Ephemeris and the earlier AGPL adapters (`281 passed, 16 skipped` in `components/horoskopos-core/tests/` and `138 passed, 4 skipped` in `tests/`, with `<= 0.0017"` modern house accuracy and `0` house mismatches). All AGPL files (`_vendor/`, `_swe.py`, `ephe/`, `crossval.py`, `LICENSES/`, `tools/vendor.py`, `tools/battery.py`) and the `legacy-agpl` extra have now been completely removed.
