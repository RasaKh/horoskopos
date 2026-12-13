# Merge Provenance & Deduplication Record

Date: 2026-12-12  
Target workspace: `/home/ubuntu/Project/horoskopos`  
Staging workspace: `/tmp/horoskopos_staging` (cleaned up after verification)

## 1. Source Inventory (`hexus` Archives and Folders)

### Application Sources

| Staging ID | Source Archive / Folder | Archive SHA256 | Role in Merge |
|---|---|---|---|
| `app_dir_main` | Unpacked `horoskopos/` main folder | — | **Used as base app** (567 non-`.heph` files + richest LLM reading guide) |
| `app_dir_newfolder` | Unpacked `New Folder/` app copy | — | **Skipped (exact duplicate)** of `app_dir_main` app tree; embedded `components/horoskopos-core/` matches `core_zip_6` |
| `app_zip_hellenistic_v2` | `horoskopos-hellenistic-lots-v2(1).zip` | `beab502bd5cdf3cdc8b700cbb674768a743c79b2a08a352b8f59d2cf180cc4b0` | **Skipped (exact duplicate)** of `app_dir_main` (identical across all 582 app files excl. `components/horoskopos-core/`) |
| `app_zip_base` | `horoskopos.zip` | `04075d007bd4125a37c6d5d32b5e8cba7975c915755d5f5632955a82ce665bab` | **Superseded** earlier snapshot (551 files; lacks `src/horoskopos_core/`, `ephemeris-core-status.md`, and reading-guide modules `12`–`18`); `horoskopos(1).zip` skipped as exact duplicate (`04075d007bd4125a37c6d5d32b5e8cba7975c915755d5f5632955a82ce665bab`) |
| `app_zip_final1` | `horoskopos-Final1.zip` | `b147ff11ec1973a27052d71dc9d358987e404f26f1faed9b419c88ceeb205076` | **Core branch (MIT), not app**; recovered 3 hardened tests + 8 hardened CLI tools |

### `horoskopos-core` & Tileset Sources

| Staging ID | Source Archive / Folder | Archive SHA256 | Role in Merge |
|---|---|---|---|
| `core_zip_6` | `horoskopos-core(6).zip` | `88a1b7cd77c9cbf2b1e7d8d7846396d1b61975f63db7c789fb803dfa6cce57db` | **Canonical MIT v0.3.0 core** (`horoskopos_core/` + `vedic/`, `libheph` 0.3.0, HEPH2 `build_ephem.py`/`rechunk.py`/`check_dist.py`, 15 default `.heph` + 3 `.plan.json`); `New Folder/horoskopos-core.zip` skipped as exact duplicate (`88a1b7cd77c9cbf2b1e7d8d7846396d1b61975f63db7c789fb803dfa6cce57db`), and empty `New Folder/horoskopos-core/` folder skipped |
| `core_zip_2` | `horoskopos-core(2).zip` | `38f4335fc1fdd952ea5c8dbb3f84b8efd9a95439436c827178fde7cc5ef9dd03` | **Superseded HEPH1 v0.2.0**, except dropped sections restored into `docs/ephemeris-format.md` |
| `core_zip_1` | `horoskopos-core(1).zip` | `153c507dd050137b3f89cb0bf3d2a22dad5f7eb5e885c71879a2fe820c808545` | **Superseded** initial HEPH1 v0.1.0 release |
| `core_dir_main` | Unpacked `horoskopos-core/` folder | — | **Superseded** hybrid (`core_zip_2` base with `horoskopos_core/`, `rechunk.py`, `test_heph2.py`, `test_vedic.py` overlaid from `core_zip_6`) |
| `tiles_7z` | `horoskopos-core-tiles.7z.001`..`.006` | `001`: `c82407ad28ae09d82def7456f5ec1a0df264f733fabbfbab19a4d82dc11e34f8`<br>`002`: `80976cc1f6fe7762f8460749e1841ad6cef6205ec8a5b6be0393cf91ab92b599`<br>`003`: `f5ae52791f8406d9b106f20742d5e127df6aae4f0c2df46a8c9b23a7bb2c2aa2`<br>`004`: `27579bc30c0f5e6f3e65a921446eb64124a307eee10e5330c6881d22ded0a08`<br>`005`: `44092523e49d29772c6a9fd6a187a787cab8dec20c63ad297af8bb3f56e1fe`<br>`006`: `cef9911ede98c946c6be29ec4c70daf54a3c42e4d7454d264f521445a49c0961` | **Used** for all 54 multi-millennia bolt-on tile `.heph` files |
| `loose_asteroids` | `asteroids_0_1000.heph` | `d8b07cfd96dbd8592a4a7c712833add9342f110a94c69ed59b4a55c092bc84a4` | **Skipped (exact duplicate)** of `tiles_7z/horoskopos-core/dist/asteroids_0_1000.heph` (960,416 B) |

## 2. Identification of `horoskopos-Final1.zip`

Despite its filename, `horoskopos-Final1.zip` (`app_zip_final1/horoskopos-Final1/`) is a **`horoskopos-core` v0.3.0 branch**, not the integrated `horoskopos` application:
- Its `pyproject.toml` declares `name = "horoskopos-core"` and `license = "MIT"`, with zero AGPL or Swiss Ephemeris dependencies.
- It shares the identical `horoskopos_core/` (19 files including `vedic/`, `apparent_star()`, `ayanamsa="spica"`) and `c/include/heph.h` (0.3.0) / `c/src/heph.c` (1520L) with `core_zip_6`, plus a nested partial copy accidentally unpacked inside `c/` (`c/c/`, `c/horoskopos_core/`, `c/pyproject.toml`, and `c/README.md` overwritten).
- It predates `core_zip_6` on HEPH2 tooling (`tools/rechunk.py`, HEPH2 `build_ephem.py`, `f.segments` in `check_dist.py`, HEPH2 `c/tests/fuzz.py`, HEPH2 `dist/*.heph`), **but uniquely carries a "fourth review" hardening pass** on `tests/` and `tools/*.py` that was missing from `core_zip_6`.

## 3. Component & Regression Merge Summary

1. **Base application (`app_dir_main`):** Copied into `/home/ubuntu/Project/horoskopos/` (excluding `components/horoskopos-core/`, `src/horoskopos_core/`, `__pycache__/`, `*.pyc`), retaining `docs/reading-guide/` (`00`–`90`, `PROMPT.md`, and Hellenistic modules `12`–`18`).
2. **Canonical MIT core (`core_zip_6` → `components/horoskopos-core/`):** Copied excluding obsolete pre-refactor `src/` and `dist/*.heph`. Preserved `c/` (`libheph` 0.3.0), `data/de441/`, `horoskopos_core/` (19 files), `README.md` (49L), `c/README.md` (81L), `test_heph2.py`, `test_vedic.py`, and HEPH2 tools (`build_ephem.py`, `rechunk.py`, `check_dist.py`).
3. **Recovered `final1` tests & tools (`app_zip_final1`):**
   - Recovered `test_format.py` (328L), `test_apparent.py` (92L, default `SWE_PATH` updated to resolve `../../../src/horoskopos/ephe`), and `test_ephem.py` (109L).
   - Recovered 8 hardened tools (`add_checks.py`, `check_centaurs.py`, `convert_oae.py`, `de441_truth.py`, `integrate_centaurs.py`, `sources.py`, `survey.py`, `tiles.py`) and updated `sys.path` in the 5 tools referencing `.../src` so all tools import the canonical `horoskopos_core/` at component root.
4. **Restored format docs (`core_zip_2` + `core_zip_6` → `components/horoskopos-core/docs/ephemeris-format.md`):** Merged `core_zip_2` sections accidentally dropped in `core_zip_6` (full centaur RK4 half-day step-size check `0.000006"`/`0.0075"`/`0.06"`, deepest encounters `0.18 AU` Saturn / `0.47`/`0.62 AU` Pholus, JPL accuracy `0.015"`/`0.07"` Chiron & `0.03"`/`0.10"` Pholus with Sun starting-velocity note, dynamical-sensitivity caveat, `## Header specification (HEPH1)` strict JSON rules/field table, and the `precession=` model comparison table) onto `core_zip_6`'s `HEPH2` specification.
5. **Synchronized packaged core (`src/horoskopos_core/`):** Replaced the stale `core_zip_2` `HEPH1`-only copy in `src/horoskopos_core/` with all 19 canonical v0.3.0 files from `components/horoskopos-core/horoskopos_core/`.
6. **App boundary preserved:** `horoskopos.Subject` continues to use `horoskopos._swe` (AGPL Swiss Ephemeris) until the migration criteria in `docs/architecture/ephemeris-core-status.md` are completed.

## 4. Final `.heph` Tileset Layout

- **`components/horoskopos-core/dist/` (63 files: 3 `.plan.json` + 60 `.heph`):**
  - 3 build plan manifests (`planets.plan.json`, `asteroids.plan.json`, `centaurs.plan.json`) from `core_zip_6`.
  - 6 lite/core `.heph` files from `core_zip_6`: `planets-lite_1500_2500.heph` (HEPH2), `planets_1000_3000.heph` (HEPH2), `asteroids-lite_1500_2500.heph` (HEPH1), `asteroids_1000_3000.heph` (HEPH1), `centaurs-lite_1500_2500.heph` (HEPH1), `centaurs_1000_3000.heph` (HEPH1).
  - 54 1,000-year bolt-on tile `.heph` files from `tiles_7z`: 30 planet tiles (28 HEPH2 + 2 edge HEPH1), 15 asteroid tiles (HEPH1), and 9 centaur tiles (HEPH1; identical parsed JSON/payload to `core_zip_6`'s centaur tiles, differing only in JSON key order).
- **`src/horoskopos_core/dist/` (18 files: 3 `.plan.json` + 15 `.heph`):**
  - Complete default `core_zip_6/dist/` set (3 `.plan.json` + 6 lite/core files + 9 centaur tiles), omitting the 45 multi-millennia planet and asteroid bolt-on tiles to keep the Python wheel compact.
