"""Build HEPH2 ephemeris files (one group, one time range per file).

Groups: planets (DE441), asteroids (JPL sb441-n16), centaurs (JPL Horizons).
Storage frames, chosen per body by measured compressed size:
  geo   geocentric position (Moon)
  ssb   barycentric position
  helio heliocentric position (reader adds the Sun)
  elem  heliocentric equinoctial elements (reader adds the Sun)
Each channel is a Chebyshev series per fixed-length slice, quantized to
integers; every slice is checked against the source before it is accepted.
"""
from __future__ import annotations

import sys
import time

import numpy as np
from numpy.polynomial import chebyshev as C

from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from horoskopos_core import _elements as E  # noqa: E402
from horoskopos_core import _heph  # noqa: E402

AU = 149597870.7
GRID0 = 2440400.5  # slice grid origin; slices extend both ways from here
MAXDEG = 64

# id, name, candidate frames, candidate slice lengths (days), closest
# geocentric distance (AU), arcsec budget at scale 1. Planet budgets are split
# so the summed geocentric error stays below Swiss Ephemeris's own max
# deviation from DE441.
SHORT, MID, LONG = (16, 32, 64, 128, 256), (64, 128, 256, 512, 1024, 2048), (512, 1024, 2048, 4096, 8192)
GROUPS = {
    "planets": [
        (301, "moon",    ("geo",),  (8, 16, 32, 64), 356_000 / AU, 0.0009),
        (3,   "emb",     ("ssb",),  SHORT, 0.264, 0.0002),
        (10,  "sun",     ("ssb",),  SHORT, 0.549, 0.0002),   # tight: Mercury is heliocentric
        (1,   "mercury", ("elem", "ssb"), (32, 64, 128), 0.549, 0.0006),
        (2,   "venus",   ("ssb",),  SHORT, 0.264, 0.0007),
        (4,   "mars",    ("ssb",),  SHORT, 0.372, 0.0007),
        (5,   "jupiter", ("ssb",),  LONG,  3.95,  0.0007),
        (6,   "saturn",  ("ssb",),  LONG,  7.99,  0.0007),
        (7,   "uranus",  ("ssb",),  LONG,  17.3,  0.0007),
        (8,   "neptune", ("ssb",),  LONG,  28.8,  0.0007),
        (9,   "pluto",   ("ssb",),  LONG,  28.6,  0.0007),
    ],
    # 0.01": JPL's sb441 file itself jumps ~0.3 km at its 32-day record edges
    "asteroids": [(2000000 + num, name, ("helio", "elem"), MID, 0.7, 0.01) for num, name in [
        (1, "ceres"), (2, "pallas"), (3, "juno"), (4, "vesta"), (7, "iris"), (10, "hygiea"),
        (15, "eunomia"), (16, "psyche"), (31, "euphrosyne"), (52, "europa"), (65, "cybele"),
        (87, "sylvia"), (88, "thisbe"), (107, "camilla"), (511, "davida"), (704, "interamnia")]],
    "centaurs": [(20002060, "chiron", ("helio", "elem"), LONG, 7.0, 0.001),
                 (20005145, "pholus", ("helio", "elem"), LONG, 7.0, 0.001)],
}
GM_BODY = {1: 4.9125001948893182e-11 * AU**3}  # DE441 GM(Mercury); small bodies negligible


class ElemUnsuitable(ValueError):
    """Mean longitude drifts too far from one linear mean motion in this range."""


class Channel:
    """Maps a body to the channels being compressed, and back to position."""

    def __init__(self, src, nid, frame, jd_a, jd_b):
        self.src, self.nid, self.frame, self.meta = src, nid, frame, {}
        if frame == "elem":
            from sources import GMS

            self.mu = GMS + GM_BODY.get(nid, 0.0)
            jj = np.linspace(jd_a, jd_b, int((jd_b - jd_a) / 5) + 2)  # 5-day steps: no aliasing
            el = E.from_state(*src.helio_pv(nid, jj), self.mu)
            lam = np.unwrap(el[5])
            self.nmot, self.L0 = np.polyfit(jj - jd_a, lam, 1)
            # The stored channel is the residual from this linear reference,
            # wrapped to (-pi, pi]. Require it to stay well inside that range
            # everywhere, so no 2*pi jump can occur inside a slice.
            if np.abs(lam - self.L0 - self.nmot * (jj - jd_a)).max() > np.pi / 2:
                raise ElemUnsuitable("mean-longitude residual exceeds pi/2")
            self.t0 = jd_a
            a0 = float(el[0].mean())
            self.scale = np.array([1.0, a0, a0, 2 * a0, 2 * a0, a0])
            self.meta = {"mu": self.mu, "t0": jd_a, "L0": float(self.L0), "nmot": float(self.nmot),
                         "scale": self.scale.tolist()}
        self.nchan = 6 if frame == "elem" else 3

    def channels(self, jd):
        if self.frame == "geo":
            return self.src.geo(self.nid, jd)
        if self.frame == "ssb":
            return self.src.ssb(self.nid, jd)
        if self.frame == "helio":
            return self.src.helio(self.nid, jd)
        el = E.from_state(*self.src.helio_pv(self.nid, jd), self.mu)
        el[5] = np.angle(np.exp(1j * (el[5] - self.L0 - self.nmot * (jd - self.t0))))
        return el * self.scale[:, None]

    def position(self, ch, jd):
        """channels -> position in the same frame as truth()"""
        if self.frame != "elem":
            return ch
        el = ch / self.scale[:, None]
        el[5] += self.L0 + self.nmot * (jd - self.t0)
        return E.to_position(el)

    def truth(self, jd):
        if self.frame == "elem":
            return self.src.helio(self.nid, jd)
        return self.channels(jd)


def fit(ch, starts, L, n):
    xn = np.cos(np.pi * (np.arange(n + 1) + 0.5) / (n + 1))
    jd = (starts[:, None] + L * (xn[None, :] + 1) / 2).ravel()
    y = ch.channels(jd).reshape(ch.nchan, len(starts), n + 1)
    coef = np.linalg.solve(C.chebvander(xn, n), np.moveaxis(y, 2, 0).reshape(n + 1, -1))
    return coef.reshape(n + 1, ch.nchan, len(starts)).transpose(2, 1, 0)  # (slice, chan, k)


class Checker:
    """Dense truth per slice, cached: Chebyshev-Lobatto points plus midpoints."""

    def __init__(self, ch, starts, L, npts=72):
        x = np.cos(np.pi * np.arange(npts) / (npts - 1))
        self.x = np.concatenate([x, (x[1:] + x[:-1]) / 2])
        self.jd = (starts[:, None] + L * (self.x[None, :] + 1) / 2).ravel()
        self.ch, self.ns = ch, len(starts)
        self.tru = ch.truth(self.jd)

    def err(self, coef):
        n = coef.shape[2] - 1
        est = np.einsum("tk,sak->ast", C.chebvander(self.x, n), coef).reshape(coef.shape[1], -1)
        try:
            pos = self.ch.position(est, self.jd)
        except ValueError:            # elements left the closed-orbit domain
            return np.full(self.ns, np.inf)
        return np.linalg.norm(pos - self.tru, axis=0).reshape(self.ns, -1).max(1)


FIT_SHARE = 0.5      # unquantized fit error budget (fraction of tol)
TOTAL_SHARE = 0.92   # fit + quantization, as checked at 143 points per slice
MAX_Q_STEPS = 200
INT_LIMIT = 2.0**62


def quantize(chks_coefs, q, tol):
    """Shrink q until every slice meets TOTAL_SHARE*tol. Returns (q, ints, err)
    or None if the fit itself is too poor, q underflows the integer range, or
    the iteration cap is hit (callers then fall back to shorter slices)."""
    fit_err = max(chk.err(cf).max() for chk, cf in chks_coefs)
    if not fit_err <= 0.85 * tol:
        return None
    for _ in range(MAX_Q_STEPS):
        if max(np.abs(cf).max() for _, cf in chks_coefs) / q >= INT_LIMIT:
            return None
        ints = [np.rint(cf / q).astype(np.int64) for _, cf in chks_coefs]
        err = max(chk.err(ii * q).max() for (chk, _), ii in zip(chks_coefs, ints))
        if err <= TOTAL_SHARE * tol:
            return q, ints, err, fit_err
        q *= 0.95
    return None


def compress(ch, starts, L, n, tol):
    """Smallest degree >= n fitting every slice within FIT_SHARE*tol, then the
    largest quantum meeting the total budget. None if impossible."""
    chk = Checker(ch, starts, L)
    while True:
        coef = fit(ch, starts, L, n)
        if chk.err(coef).max() <= FIT_SHARE * tol:
            break
        n += 1
        if n > MAXDEG:
            return None
    r = quantize([(chk, coef)], tol * 2.0 / np.sqrt(n + 1), tol)
    if r is None:
        return None
    q, ints, err, fit_err = r
    return n, q, ints[0], err, fit_err


def encode(ints):
    """(delta, blob, raw_len) for the smaller of plain and delta coding."""
    best = None
    for d in (False, True):
        try:
            blob, rl = _heph.encode_body(ints, d)
        except OverflowError:
            continue
        if best is None or len(blob) < len(best[1]):
            best = (d, blob, rl)
    if best is None:
        raise RuntimeError("coefficients cannot be encoded")
    return best


CHUNK_BYTES = 4 * 1024 * 1024   # decoded float64 per HEPH2 chunk (RAM touched per query era)


def encode_segments(ints, i0, L, span):
    """Encode one body as HEPH2 chunks of whole slices that decode
    independently (1 chunk when decoded size <= CHUNK_BYTES, multiple chunks
    when > CHUNK_BYTES). Returns (delta, chunks, blobs, raw_lens); `chunks` is
    the header's non-empty chunk list. Each segment is decoded again and
    compared with the input, so a bad encode cannot ship."""
    nslices, nchan, nk = ints.shape
    best = None
    for d in (False, True):
        try:
            meta, blobs, rls = _heph.encode_body_chunks(ints, d, i0, L, GRID0,
                                                        max_decoded_bytes=CHUNK_BYTES, span=span)
        except OverflowError:
            continue
        size = sum(len(b) for b in blobs)
        if best is None or size < best[0]:
            best = (size, d, meta, blobs, rls)
    if best is None:
        raise RuntimeError("coefficients cannot be encoded")
    _, delta, meta, blobs, rls = best
    if not meta:
        raise RuntimeError("encode_body_chunks returned no chunks")
    for m, blob in zip(meta, blobs):
        a = m["i0"] - i0
        if not np.array_equal(_heph.decode_body(blob, m["nslices"], nk - 1, delta, nchan),
                              ints[a:a + m["nslices"]]):
            raise RuntimeError("chunk encode/decode round trip failed")
    return delta, meta, blobs, rls


def sample_starts(L, jd_a, jd_b):
    """Up to ~110 years of whole slices centred in [jd_a, jd_b], or None."""
    k = min(int(40000 // L), int((jd_b - jd_a) // L) - 2)
    if k < 2:
        return None
    first = np.ceil((0.5 * (jd_a + jd_b) - k * L / 2 - GRID0) / L)
    return GRID0 + L * (first + np.arange(k))


def choose(ch, Ls, tol, jd_a, jd_b):
    """(bytes/day, L, n) with the smallest real compressed size on a sample,
    or None if no candidate slice length works."""
    best, n0 = None, 3
    for L in Ls:
        starts = sample_starts(L, jd_a, jd_b)
        if starts is None:
            continue
        r = compress(ch, starts, L, n0, tol)
        if r is None:
            continue
        n0 = r[0]
        size = len(encode(r[2])[1]) / (len(starts) * L)
        if best is None or size < best[0]:
            best = (size, L, r[0])
    return best


EDGE_MAX_L = 512  # days; caps how far an edge tile can fall short of the source limit


def build_body(src, nid, name, frame, L, n, tol, lo, hi, a, b, chunk_days):
    """Fit one body over [a, b] (inside source limits [lo, hi]) with slice
    length L, halving L whenever any chunk cannot be fitted or quantized.
    Returns a dict of results, or None if the range holds no whole slice."""
    while True:
        i0 = int(np.floor((a - GRID0) / L))
        i1 = int(np.ceil((b - GRID0) / L))
        if GRID0 + i0 * L < lo:
            i0 += 1
        if GRID0 + i1 * L > hi:
            i1 -= 1
        if i1 <= i0:
            return None
        ch = Channel(src, nid, frame, GRID0 + i0 * L, GRID0 + i1 * L)
        idx = np.arange(i0, i1)
        per = max(4, int(chunk_days // L))
        chunks = [GRID0 + L * idx[j:j + per].astype(float) for j in range(0, len(idx), per)]
        # pass 1: one degree and a starting quantum valid for every chunk
        nmax, qmin, ok = max(3, n - 2), np.inf, True
        for starts in chunks:
            r = compress(ch, starts, L, nmax, tol)
            if r is None:
                ok = False
                break
            nmax, qmin = r[0], min(qmin, r[1])
        # pass 2: refit every chunk at the common degree, quantize, re-verify
        if ok:
            cc = [(Checker(ch, st, L), fit(ch, st, L, nmax)) for st in chunks]
            r = quantize(cc, qmin, tol)
            if r is not None:
                q, ints, err, fit_err = r
                return dict(ch=ch, L=L, n=nmax, q=q, i0=i0, idx=idx, ints=np.concatenate(ints),
                            err=err, fit_err=fit_err)
        if L <= 8:
            raise RuntimeError(f"{name}: cannot fit even with 8-day slices")
        print(f"  {name}: no fit at L={L}, retrying with L={L // 2}", flush=True)
        L, n = L // 2, 3


def build(out, group, src, jd_a, jd_b, plan=None, scale=1.0, extra_header=None, chunk_days=40000):
    """Compress `group` from `src` over [jd_a, jd_b] into `out`. `plan` maps
    body name -> (frame, L, n) to skip the search (used for tiles after the
    first). Returns the plan used, or None if no body has data here. Slices
    extend outward past [jd_a, jd_b] so neighbouring tiles share exact
    boundaries; where the source data ends first (edge tiles), slices stay
    inside it and are capped at EDGE_MAX_L days so every body ends within
    EDGE_MAX_L of the same point."""
    from de441_truth import ARCSEC
    from sources import GMS

    header = {"format": _heph.FORMAT, "group": group, "timescale": "TDB", "frame": "ICRF",
              "unit": "km", "grid0": GRID0, "scale": scale,
              "constants": {"AU": AU, "CLIGHT": 299792.458, "GMS": GMS},
              "bodies": [], **(extra_header or {})}
    if group == "planets":
        header["constants"]["EMRAT"] = src.tr.emrat
    blobs, raw_lens, used, span = [], [], {}, None
    for nid, name, frames, Ls, dmin, asec in GROUPS[group]:
        lo, hi = src.body_span(nid) if hasattr(src, "body_span") else src.span
        a, b = max(jd_a, lo), min(jd_b, hi)
        if b - a < 2 * EDGE_MAX_L:
            print(f"  {name:10s} no data in this range, skipped", flush=True)
            continue
        edge = jd_a - 8192 < lo or jd_b + 8192 > hi
        if edge:
            Ls = tuple(L for L in Ls if L <= EDGE_MAX_L) or (min(Ls),)
        t = time.time()
        tol = dmin * AU * asec * scale * ARCSEC
        cands = []
        if plan and name in plan and (not edge or plan[name][1] <= EDGE_MAX_L):
            cands = [tuple(plan[name])]
        else:
            for fr in frames:
                try:
                    best = choose(Channel(src, nid, fr, a, b), Ls, tol, a, b)
                except ElemUnsuitable:
                    continue
                if best is not None:
                    cands.append((best[0], fr, best[1], best[2]))
            cands = [c[1:] for c in sorted(cands)]
        res = None
        for frame, L, n in cands + [(fr, max(Ls), 3) for fr in frames]:
            try:
                res = build_body(src, nid, name, frame, L, n, tol, lo, hi, a, b, chunk_days)
            except ElemUnsuitable:
                print(f"  {name}: elements unsuitable here, trying another frame", flush=True)
                continue
            break
        if res is None:
            print(f"  {name:10s} no whole slice fits in this range, skipped", flush=True)
            continue
        ch, L, i0, idx, ints = res["ch"], res["L"], res["i0"], res["idx"], res["ints"]
        bspan = [max(a, GRID0 + i0 * L), min(b, GRID0 + (i0 + len(idx)) * L)]
        delta, chunks, bl, rls = encode_segments(ints, i0, L, bspan)
        span = bspan if span is None else [min(span[0], bspan[0]), max(span[1], bspan[1])]
        entry = {"id": nid, "name": name, "frame": ch.frame, "L": L, "n": res["n"],
                 "nchan": ch.nchan, "q": res["q"], "delta": delta, "tol_km": tol,
                 "max_err_km": float(res["err"]), "span": bspan, **ch.meta,
                 **({"precise_span": [float(x) for x in src.precise[nid]],
                     "usable_span": [float(x) for x in src.spans[nid]]}
                    if hasattr(src, "precise") else {})}
        entry["chunks"] = chunks
        header["bodies"].append(entry)
        blobs += bl
        raw_lens += rls
        blob = b"".join(bl)
        used[name] = (ch.frame, L, res["n"])
        print(f"  {name:10s} {ch.frame:5s} L={L:<5d} n={res['n']:<3d} slices={len(idx):<6d} "
              f"fit={res['fit_err']/tol:.2f} total={res['err']/tol:.2f}  {len(blob)/1e6:6.3f} MB "
              f"({time.time()-t:.0f}s)", flush=True)
    if span is None:
        return None
    header["span"] = span   # union of the bodies' spans; each body has its own
    _heph.write(out, header, blobs, raw_lens)
    return used


if __name__ == "__main__":
    import argparse

    from sources import PlanetSource
    ap = argparse.ArgumentParser(description="single planets file (see tiles.py for the full set)")
    ap.add_argument("out")
    ap.add_argument("jd_a", type=float)
    ap.add_argument("jd_b", type=float)
    ap.add_argument("kernels", nargs="+")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    build(a.out, "planets", PlanetSource(*a.kernels), a.jd_a, a.jd_b, scale=a.scale)
