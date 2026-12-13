"""C reader vs Python reader: positions AND velocities, every body, random
dates drawn inside each coverage interval (gap-aware), plus interval edges.
Run with the ASan build so the C side is also memory-checked."""
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from horoskopos_core import Ephemeris  # noqa: E402
from horoskopos_core.ephem import _intersect  # noqa: E402

POS_REL_TOL = 1e-11
VEL_REL_TOL = 1e-7


def sample(intervals, n, rng):
    lens = np.array([hi - lo for lo, hi in intervals], dtype=float)
    pick = rng.choice(len(intervals), size=n, p=lens / lens.sum())
    lo = np.array([intervals[i][0] for i in pick])
    hi = np.array([intervals[i][1] for i in pick])
    f = rng.uniform(0, 1, n)
    edges = [x for lo_, hi_ in intervals for x in (lo_, hi_)]
    return np.concatenate([lo * (1 - f) + hi * f, edges])


def _effective_cov(eph, body, center):
    cov = eph.coverage(body)
    if body == "moon" and center == "earth":
        return cov
    if body in ("moon", "earth") or center == "earth":
        cov = _intersect(cov, eph.coverage("earth"))
    info = eph.body_info(body)
    if any(b["frame"] in ("helio", "elem") for b in info):
        cov = _intersect(cov, eph.coverage("sun"))
    return cov


def main(exe, dist, n=1500):
    eph = Ephemeris(dist)
    rng = np.random.default_rng(7)
    worst = {"pos_m": 0.0, "pos_rel": 0.0, "vel_rel": 0.0}
    count = 0
    for body in eph.bodies:
        for center in ("ssb", "earth"):
            if body == center:
                continue
            cov = _effective_cov(eph, body, center)
            if not cov:
                continue
            t = sample(cov, n, rng)
            out = subprocess.run([exe, "-d", dist, "-b", body, "-c", center, "-v"],
                                 input="\n".join(f"{x:.17g}" for x in t), capture_output=True, text=True)
            if out.returncode != 0 or "ERROR" in out.stdout or out.stderr:
                print("FAIL", body, center, out.stderr[:800], out.stdout[:300])
                return 1
            lines = out.stdout.strip().splitlines()
            if len(lines) != t.size:
                print(f"FAIL {body} {center}: expected {t.size} lines, got {len(lines)}")
                return 1
            c = np.array([[float(v) for v in l.split()[1:]] for l in lines]).T
            p, v = eph.state(body, t, center=center)
            dp = np.linalg.norm(c[:3] - p, axis=0)
            dv = np.linalg.norm(c[3:] - v, axis=0)
            pnorm = np.linalg.norm(p, axis=0)
            vnorm = np.linalg.norm(v, axis=0)
            worst["pos_m"] = max(worst["pos_m"], float(dp.max() * 1000))
            worst["pos_rel"] = max(worst["pos_rel"], float((dp / pnorm).max()))
            worst["vel_rel"] = max(worst["vel_rel"], float((dv / vnorm).max()))
            count += t.size
    print(f"{count} states, {len(eph.bodies)} bodies: max |C-Python| position {worst['pos_m']:.3g} m "
          f"(relative {worst['pos_rel']:.2g}); velocity relative {worst['vel_rel']:.2g}")
    if count == 0:
        print("FAIL: no states checked")
        return 1
    if not (worst["pos_rel"] < POS_REL_TOL and worst["vel_rel"] < VEL_REL_TOL):
        print(f"FAIL: tolerance exceeded (pos_rel<{POS_REL_TOL}, vel_rel<{VEL_REL_TOL})")
        return 1
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("usage: crosscheck.py HEPH_QUERY DIST_DIR [N]")
    n_arg = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
    sys.exit(main(sys.argv[1], sys.argv[2], n_arg))
