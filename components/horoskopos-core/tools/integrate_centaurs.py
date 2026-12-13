"""Numerically integrate Chiron and Pholus beyond JPL Horizons' 1600-2500 window.

Model (barycentric, ICRF, km & days):
  * Newtonian attraction of the Sun, Mercury, Venus, Earth-Moon barycentre,
    and the Mars..Pluto system barycentres (DE441 GM values), positions from
    our own .heph planet files;
  * Sun's post-Newtonian (Schwarzschild) term;
  * classic 4th-order Runge-Kutta, fixed 1-day step (convergence checked
    against 0.5-day steps).
Initial state: JPL Horizons heliocentric vector at the epoch, converted to
barycentric with our Sun. Chaos: clones offset by DX_KM in random directions
are integrated alongside; their spread measures how far the orbit is
predictable.

usage: python integrate_centaurs.py OUT.npz YEAR_FROM YEAR_TO
           [--step 1.0] [--dist DIR] [--horizons-dir DIR] [--de441 P1.bsp P2.bsp]
           [--no-clones]
YEAR_FROM must be before 2000 and YEAR_TO after it (the run starts at the
epoch and goes both ways). The output also records each body's closest
approach to every perturber, to locate the deep encounters.
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from horoskopos_core import Ephemeris  # noqa: E402
from sources import HorizonsSource, PlanetSource  # noqa: E402
from tiles import year_jd  # noqa: E402

AU = 149597870.7
C = 299792.458 * 86400.0                      # km/day
GM_AU = {  # DE441, AU^3/day^2
    "sun": 2.9591220828411956e-04, "mercury": 4.9125001948893182e-11,
    "venus": 7.2434523326441187e-10, "emb": 8.9970113929473466e-10,
    "mars": 9.5495488297258119e-11, "jupiter": 2.8253458252257917e-07,
    "saturn": 8.4597059933762903e-08, "uranus": 1.2920265649682399e-08,
    "neptune": 1.5243573478851939e-08, "pluto": 2.1750964648933581e-12,
}
PERTURBERS = list(GM_AU)
GM = np.array([GM_AU[b] * AU**3 for b in PERTURBERS])  # km^3/day^2
GMS = GM[0]
EPOCH = 2451547.5                                       # 2000-Jan-04 TDB, on the Horizons 5-day grid
BODIES = {20002060: "chiron", 20005145: "pholus"}
NCLONE = 6
DX_KM = 10.0


def accel(r, v, P):
    """r, v: (K,3) barycentric; P: (NB,3) perturber positions."""
    d = r[:, None, :] - P[None, :, :]                          # (K, NB, 3)
    inv3 = np.sum(d * d, axis=2) ** -1.5
    a = -np.einsum("b,kb,kbc->kc", GM, inv3, d)
    # Sun 1PN (Schwarzschild, PPN beta=gamma=1); Sun's own velocity neglected
    rs = d[:, 0, :]
    rn = np.linalg.norm(rs, axis=1)[:, None]
    rv = np.sum(rs * v, axis=1)[:, None]
    v2 = np.sum(v * v, axis=1)[:, None]
    a += GMS / (C * C * rn**3) * ((4 * GMS / rn - v2) * rs + 4 * rv * v)
    return a


def planet_grid(eph, t0, n, h):
    """Perturber positions at t0 + k*h/2, k = 0..2n  -> (2n+1, NB, 3)."""
    t = t0 + 0.5 * h * np.arange(2 * n + 1)
    return np.stack([eph.position(b, t).T for b in PERTURBERS], axis=1)


def integrate(eph, y0, t0, t1, h, chunk_days=36525.0, record_every=1, main_idx=None):
    """RK4 from t0 to t1 (either direction). y0: (K,6). Returns
    (times, states, closest) where closest[k, b] is the minimum distance
    (km) of orbit main_idx[k] from perturber b over the run."""
    h = abs(h) * (1 if t1 > t0 else -1)
    nsteps = int(abs(t1 - t0) // abs(h))        # floor: never overshoot t1 / coverage
    per = max(1, int(chunk_days // abs(h)))
    y = y0.copy()
    nrec = nsteps // record_every + 2
    times = np.empty(nrec)
    states = np.empty((nrec,) + y0.shape)
    times[0], states[0] = t0, y
    idx = np.arange(y0.shape[0]) if main_idx is None else np.asarray(main_idx, dtype=int)
    closest = np.full((len(idx), len(PERTURBERS)), np.inf)
    j = 1
    done = 0
    while done < nsteps:
        n = min(per, nsteps - done)
        t = t0 + done * h                       # exact step times, no drift
        G = planet_grid(eph, t, n, h)
        for i in range(n):
            P0, Pm, P1 = G[2 * i], G[2 * i + 1], G[2 * i + 2]
            r, v = y[:, :3], y[:, 3:]
            dist = np.linalg.norm(r[idx, None, :] - P0[None, :, :], axis=2)
            np.minimum(closest, dist, out=closest)
            k1v, k1a = v, accel(r, v, P0)
            k2v, k2a = v + 0.5 * h * k1a, accel(r + 0.5 * h * k1v, v + 0.5 * h * k1a, Pm)
            k3v, k3a = v + 0.5 * h * k2a, accel(r + 0.5 * h * k2v, v + 0.5 * h * k2a, Pm)
            k4v, k4a = v + h * k3a, accel(r + h * k3v, v + h * k3a, P1)
            y = y + (h / 6.0) * np.hstack([k1v + 2 * k2v + 2 * k3v + k4v,
                                           k1a + 2 * k2a + 2 * k3a + k4a])
            step = done + i + 1
            if step % record_every == 0 or step == nsteps:   # always keep the endpoint
                times[j], states[j] = t0 + step * h, y
                j += 1
        done += n
    return times[:j], states[:j], closest


def initial_states(planets, hz, rng, nclone=NCLONE):
    """Barycentric states at EPOCH: Horizons heliocentric vectors plus DE441's
    Sun (analytic Chebyshev position and velocity, not our compressed file)."""
    ys = []
    ps, vs = planets.tr.raw_pv(0, 10, EPOCH)
    for nid in BODIES:
        p, v = hz.helio_pv(nid, EPOCH)
        y = np.concatenate([p[:, 0] + ps[:, 0], v[:, 0] + vs[:, 0]])
        clones = [y]
        for _ in range(nclone):
            dx = rng.normal(size=3)
            clones.append(y + np.concatenate([dx / np.linalg.norm(dx) * DX_KM, np.zeros(3)]))
        ys.append(np.array(clones))
    return np.concatenate(ys)  # (n_bodies*(1+nclone), 6)


JPL_DEFAULT = os.environ.get("HOROSKOPOS_JPL_DIR", "/home/claude/jpl")


def main(out, ya, yb, step=1.0, dist="dist", hz_dir=None, de441=None, clones=True):
    hz_dir = hz_dir or str(Path(JPL_DEFAULT) / "sb")
    de441 = de441 or (str(Path(JPL_DEFAULT) / "de441_part-1.bsp"),
                      str(Path(JPL_DEFAULT) / "de441_part-2.bsp"))
    ja, jb = year_jd(ya), year_jd(yb)
    if not ja < EPOCH < jb:
        raise SystemExit(f"range must straddle the epoch (JD {EPOCH}): got {ya}..{yb}")
    eph = Ephemeris(dist)
    planets = PlanetSource(*de441)
    hz = HorizonsSource({k: str(Path(hz_dir) / f"vec_{k - 20000000}.csv") for k in BODIES})
    nclone = NCLONE if clones else 0
    y0 = initial_states(planets, hz, np.random.default_rng(42), nclone)
    rec = max(1, int(round(5.0 / step)))  # record every 5 days (Hermite-interpolated later)
    main_idx = [k * (1 + nclone) for k in range(len(BODIES))]
    res = {}
    for sign, tend in ((-1, ja), (+1, jb)):
        t = time.time()
        T, Y, cl = integrate(eph, y0, EPOCH, tend, step, record_every=rec, main_idx=main_idx)
        res[sign] = (T, Y, cl)
        print(f"integrated to year {ya if sign < 0 else yb}: {len(T)} records, {time.time()-t:.0f}s",
              flush=True)
    Tb, Yb, cb = res[-1]
    Tf, Yf, cf = res[+1]
    T = np.concatenate([Tb[::-1], Tf[1:]])
    Y = np.concatenate([Yb[::-1], Yf[1:]])
    if not np.all(np.diff(T) > 0):
        raise RuntimeError("output times are not strictly increasing")
    np.savez_compressed(out, t=T, y=Y, names=np.array(list(BODIES.values())), nclone=nclone,
                        dx_km=DX_KM, epoch=EPOCH, step=step, perturbers=np.array(PERTURBERS),
                        closest_km=np.minimum(cb, cf))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("year_from", type=int)
    ap.add_argument("year_to", type=int)
    ap.add_argument("--step", type=float, default=1.0)
    ap.add_argument("--dist", default="dist")
    ap.add_argument("--horizons-dir", default=str(Path(JPL_DEFAULT) / "sb"))
    ap.add_argument("--de441", nargs="+", default=[str(Path(JPL_DEFAULT) / "de441_part-1.bsp"),
                                                   str(Path(JPL_DEFAULT) / "de441_part-2.bsp")])
    ap.add_argument("--no-clones", action="store_true")
    a = ap.parse_args()
    main(a.out, a.year_from, a.year_to, a.step, a.dist, a.horizons_dir, tuple(a.de441),
         not a.no_clones)
