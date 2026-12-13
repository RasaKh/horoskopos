"""Build the modular file set.

  {group}-lite_1500_2500.heph   one file for everyday use
  {group}_1000_3000.heph        core
  {group}_{a}_{b}.heph          1000-year bolt-on tiles outward to the source limits

Years are astronomical (year 0 = 1 BC, -1 = 2 BC), proleptic Gregorian,
boundaries at 1 January 00:00 TDB.

usage: python tiles.py OUTDIR GROUP [GROUP...] [--only lite,core,tiles] [--scale S] [--force]
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from horoskopos_core import _heph  # noqa: E402
from build_ephem import build  # noqa: E402
from sources import IntegrationSource, PlanetSource, SpkHelioSource  # noqa: E402

JPL = os.environ.get("HOROSKOPOS_JPL_DIR", "/home/claude/jpl")
CENTAURS_NPZ = os.environ.get("HOROSKOPOS_CENTAURS_NPZ", "/home/claude/centaurs/long_v2.npz")
SOURCES = {
    "planets": lambda: PlanetSource(f"{JPL}/de441_part-1.bsp", f"{JPL}/de441_part-2.bsp"),
    "asteroids": lambda: SpkHelioSource(f"{JPL}/sb/sb441-n16.bsp"),
    "centaurs": lambda: IntegrationSource(CENTAURS_NPZ,
                                          PlanetSource(f"{JPL}/de441_part-1.bsp", f"{JPL}/de441_part-2.bsp"),
                                          [20002060, 20005145]),
}
SOURCE_NOTE = {
    "planets": "JPL DE441 (Park et al. 2021), public domain",
    "asteroids": "JPL sb441-n16 (Farnocchia 2021, IOM 392R-21-005), public domain",
    "centaurs": "Horoskopos N-body integration from JPL Horizons initial state (DE441 planets, Sun 1PN)",
}
LITE, CORE, STEP = (1500, 2500), (1000, 3000), 1000


def year_jd(y):
    """JD of 1 January 00:00 of astronomical year y, proleptic Gregorian."""
    a = (14 - 1) // 12
    yy = y + 4800 - a
    m = 1 + 12 * a - 3
    jdn = 1 + (153 * m + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045
    return jdn - 0.5


def tile_list(lo_jd, hi_jd):
    out = []
    a = CORE[0]
    while year_jd(a) > lo_jd:
        out.append((a - STEP, a))
        a -= STEP
    b = CORE[1]
    while year_jd(b) < hi_jd:
        out.append((b, b + STEP))
        b += STEP
    return out


def _existing_scale(path):
    with open(path, "rb") as f:
        h, _ = _heph.read_header(f)
    return h.get("scale")


def main(outdir, groups, only=("lite", "core", "tiles"), scale=1.0, force=False):
    os.makedirs(outdir, exist_ok=True)
    for group in groups:
        src = SOURCES[group]()
        lo, hi = src.span
        plan_path = os.path.join(outdir, f"{group}.plan.json")
        if os.path.exists(plan_path):
            with open(plan_path, encoding="utf-8") as f:
                plan = json.load(f)
        else:
            plan = None
        jobs = []
        if "core" in only or plan is None:
            jobs.append(("core", CORE))
        if "lite" in only:
            jobs.append(("lite", LITE))
        if "tiles" in only:
            jobs += [("tile", t) for t in tile_list(lo, hi)]
        for kind, (ya, yb) in jobs:
            a, b = max(year_jd(ya), lo), min(year_jd(yb), hi)
            if b - a < 30:
                continue
            name = f"{group}-lite_{ya}_{yb}.heph" if kind == "lite" else f"{group}_{ya}_{yb}.heph"
            path = os.path.join(outdir, name)
            if os.path.exists(path) and kind != "core" and not force:
                existing = _existing_scale(path)
                if existing is not None and existing != scale:
                    raise RuntimeError(
                        f"{name} already exists with scale={existing} (requested scale={scale}); "
                        f"pass --force to rebuild"
                    )
                print(f"skip {name} (exists)")
                continue
            t = time.time()
            print(f"{name}  [{kind}]", flush=True)
            used = build(path, group, src, a, b, plan=plan if kind != "core" else None, scale=scale,
                         extra_header={"source": SOURCE_NOTE[group], "kind": kind,
                                       "years": [ya, yb]})
            if used is None:
                print("  -> no bodies in range, no file", flush=True)
                continue
            if kind == "core":
                plan = used
                tmp = plan_path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(plan, f, indent=1)
                os.replace(tmp, plan_path)
            print(f"  -> {os.path.getsize(path)/1e6:.2f} MB in {time.time()-t:.0f}s", flush=True)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("outdir")
    ap.add_argument("groups", nargs="+")
    ap.add_argument("--only", default="lite,core,tiles")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    main(a.outdir, a.groups, tuple(a.only.split(",")), a.scale, a.force)
