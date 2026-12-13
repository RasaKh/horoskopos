"""Compare an integration (.npz) with Horizons vectors and report clone spread."""
import argparse
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from horoskopos_core import Ephemeris  # noqa: E402
from sources import HorizonsSource  # noqa: E402

JPL = os.environ.get("HOROSKOPOS_JPL_DIR", "/home/claude/jpl")


def ang(u, v):
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(u.T, v.T), axis=1), (u * v).sum(0))) * 3600


ap = argparse.ArgumentParser()
ap.add_argument("npz")
ap.add_argument("--dist", default="dist")
ap.add_argument("--horizons-dir", default=str(Path(JPL) / "sb"))
args = ap.parse_args()

with np.load(args.npz) as d:
    T, Y, nc = d["t"].copy(), d["y"].copy(), int(d["nclone"])
eph = Ephemeris(args.dist)
hz = HorizonsSource({20002060: str(Path(args.horizons_dir) / "vec_2060.csv"),
                     20005145: str(Path(args.horizons_dir) / "vec_5145.csv")})
for k, (nid, nm) in enumerate([(20002060, "chiron"), (20005145, "pholus")]):
    i0 = k * (1 + nc)
    m = (T >= hz.t[nid][0]) & (T <= hz.t[nid][-1])
    t = T[m]
    if t.size == 0:
        print(f"{nm}: no overlap with Horizons table")
        continue
    ours = Y[m, i0, :3].T - eph.position("sun", t)
    ref = hz.helio(nid, t)
    E = eph.position("earth", t) - eph.position("sun", t)
    a = ang(ours - E, ref - E)
    yrs = 2000 + (t - 2451545) / 365.25
    modern = a[np.abs(yrs - 2000) < 100]
    mod_str = f"{modern.max():.4f}\"" if modern.size else "n/a"
    print(f"{nm}: vs Horizons (geocentric angle) 1900-2100 max {mod_str}  "
          f"1600-2500 max {a.max():.4f}\"  at {yrs[a.argmax()]:.0f};  "
          f"|dr| max {np.linalg.norm(ours - ref, axis=0).max():.1f} km")
