"""Find the cheapest (slice length, degree, frame) per body that meets the
error budget. Prints estimated bits/day for each candidate.

Note: this exploratory script uses a uniform 0.0005" budget that predates the
per-body budgets in tools/build_ephem.py (GROUPS)."""
from __future__ import annotations

import os
import sys

import numpy as np
from numpy.polynomial import chebyshev as C

from de441_truth import ARCSEC, Truth

AU = 149597870.7
# (label, function name, args, closest geocentric distance [AU], arcsec budget)
BUDGET = 0.0005
QUANT = {
    "moon":    ("moon_geo", (), 356_000 / AU, BUDGET),
    "emb":     ("ssb", (3,), 0.264, 0.0003),
    "sun_ssb": ("ssb", (10,), 0.264, 0.0003),   # Sun error hits every planet if helio
    "sun":     ("ssb", (10,), 0.983, BUDGET),   # Sun alone (if planets stored barycentric)
}
for name, b, dmin in [("mercury", 1, 0.549), ("venus", 2, 0.264), ("mars", 4, 0.372),
                      ("jupiter", 5, 3.95), ("saturn", 6, 7.99), ("uranus", 7, 17.3),
                      ("neptune", 8, 28.8), ("pluto", 9, 28.6)]:
    QUANT[name + "_ssb"] = ("ssb", (b,), dmin, BUDGET)
    QUANT[name + "_helio"] = ("helio", (b,), dmin, BUDGET)


def survey(tr, key, lengths, degrees, nslice=48, seed=1):
    fn, args, dmin, asec = QUANT[key]
    tol = dmin * AU * asec * ARCSEC  # km
    f = getattr(tr, fn)
    rng = np.random.default_rng(seed)
    lo, hi = 2440400.5, 2440400.5 + 3431 * 365.25
    rows = []
    for L in lengths:
        t0 = rng.uniform(lo, hi - L, nslice)
        xt = np.linspace(-1, 1, 65)
        test = f(*args, (t0[:, None] + L * (xt[None, :] + 1) / 2).ravel()).reshape(3, nslice, -1)
        for n in degrees:
            xn = np.cos(np.pi * (np.arange(n + 1) + 0.5) / (n + 1))
            y = f(*args, (t0[:, None] + L * (xn[None, :] + 1) / 2).ravel()).reshape(3, nslice, -1)
            V = C.chebvander(xn, n)
            coef = np.linalg.solve(V, np.moveaxis(y, 2, 0).reshape(n + 1, -1)).reshape(n + 1, 3, nslice)
            fit = np.einsum("tk,kas->ast", C.chebvander(xt, n), coef)
            err = np.sqrt(((fit - test) ** 2).sum(0)).max()
            if err > tol * 0.5:
                continue
            q = tol * 0.5 / (n + 1)
            need = np.log2(2 * np.abs(coef) / q + 2)               # bits per coefficient
            bits = np.percentile(need, 95, axis=2).sum()            # per slice, 3 axes
            rows.append((bits / L, L, n, err / tol))
            break                                                   # smallest n for this L
    rows.sort()
    return tol, rows


if __name__ == "__main__":
    jpl = os.environ.get("HOROSKOPOS_JPL_DIR", "/home/claude/jpl")
    tr = Truth(os.path.join(jpl, "de441_part-2.bsp"))
    keys = sys.argv[1:] or list(QUANT)
    for k in keys:
        if k == "moon":
            Ls = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16]
        elif k.startswith(("mercury", "venus", "emb", "sun", "mars")):
            Ls = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128]
        else:
            Ls = [32, 64, 128, 256, 512, 1024, 2048, 4096]
        tol, rows = survey(tr, k, Ls, range(4, 40))
        print(f"{k:16s} tol={tol*1000:9.1f} m  best: " +
              "  ".join(f"L={L}/n={n}: {b:5.1f} b/d (err {e:.2f})" for b, L, n, e in rows[:3]), flush=True)
