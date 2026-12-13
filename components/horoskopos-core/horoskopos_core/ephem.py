# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Reader for HEPH2 ephemeris files (compressed JPL DE441 and small bodies).

Files are modular: a lite file, a core file and 1000-year bolt-on tiles per
group (planets, asteroids, centaurs). Give the reader any mix of files or
directories; each date is served by whichever loaded file/chunk covers it.

    eph = Ephemeris("dist/")                     # every *.heph in the folder
    eph = Ephemeris("planets-lite_1500_2500.heph", "asteroids-lite_1500_2500.heph")
    eph.position("mars", jd_tdb)                 # barycentric ICRF km
    eph.position("moon", jd_tdb, center="earth")
    eph.state("ceres", jd_tdb)                   # (position km, velocity km/day)
    eph.coverage("chiron")                       # [(jd_start, jd_end), ...] gap-aware

Mars and beyond are planetary-system barycentres, as in DE441.
Time argument is TDB Julian date.

HEPH2 files may split heavy bodies (such as the Moon) into multiple internal
chunks; each chunk is decoded lazily on first use so queries only load the
time range they actually touch into RAM.

Velocities: state() differences two positions 2h apart that are evaluated
from the *same* slices (those covering the requested date), so the result
is the derivative of one smooth polynomial: no spikes at slice, chunk or tile
boundaries, and no failures at the edge of coverage.
"""
from __future__ import annotations

import os
import threading

import numpy as np

from . import _elements as E
from . import _heph
from ._heph import CorruptData, FormatError, X_TOL  # noqa: F401  (re-exported)

AU = 149597870.7
CLIGHT = 299792.458
MAX_FRAME_DEPTH = 4
MAX_ANCHOR_SLIP = 0.5   # max 2*|jd - anchor|/L outside [-1, 1]
MAX_STEP_DAYS = 1.0     # largest h accepted by state()


class OutOfRange(ValueError):
    pass


class _Segment:
    __slots__ = (
        "name",
        "body",
        "frame",
        "n",
        "nchan",
        "L",
        "q",
        "delta",
        "i0",
        "nslices",
        "offset",
        "nbytes",
        "crc32",
        "raw_len",
        "span",
        "parent_lo",
        "parent_width",
        "coef",
        "counted",
    )

    def __init__(
        self,
        body: dict,
        seg: dict,
        span: tuple[float, float],
        parent_span: tuple[float, float],
    ):
        self.name = body["name"]
        self.body = body
        self.frame = body["frame"]
        self.n = body["n"]
        self.nchan = body["nchan"]
        self.L = float(body["L"])
        self.q = float(body["q"])
        self.delta = body["delta"]
        self.i0 = seg["i0"]
        self.nslices = seg["nslices"]
        self.offset = seg["offset"]
        self.nbytes = seg["nbytes"]
        self.crc32 = seg.get("crc32")
        self.raw_len = seg.get("raw_len")
        self.span = span
        self.parent_lo = float(parent_span[0])
        self.parent_width = float(parent_span[1] - parent_span[0])
        self.coef = None
        self.counted = False


class _File:
    def __init__(self, path):
        self.path = path
        self._fh = open(path, "rb")
        try:
            size = os.fstat(self._fh.fileno()).st_size
            self.header, self._data0 = _heph.read_header(self._fh)
            _heph.validate_header(self.header, size - self._data0)
        except BaseException:
            self._fh.close()
            self._fh = None
            raise
        self.bodies = {b["name"]: b for b in self.header["bodies"]}
        self.span = tuple(self.header["span"])
        self.grid0 = float(self.header["grid0"])
        self.segments: list[_Segment] = []
        for b in self.header["bodies"]:
            bspan = tuple(b.get("span", self.span))
            for ch in b["chunks"]:
                self.segments.append(_Segment(b, ch, tuple(ch["span"]), bspan))
        self._pending = 0
        self._lock = threading.Lock()

    def _close_locked(self, clear_cache=False):
        if self._fh is not None:
            self._fh.close()
            self._fh = None
        if clear_cache:
            for seg in self.segments:
                seg.coef = None

    def close(self):
        with self._lock:
            self._close_locked(clear_cache=True)

    def __del__(self):
        fh = getattr(self, "_fh", None)
        if fh is not None:
            try:
                fh.close()
            except Exception:
                pass
            self._fh = None

    def _coefs(self, seg: _Segment):
        c = seg.coef                      # attribute reads are atomic in CPython
        if c is not None:
            return c
        with self._lock:
            if seg.coef is None:
                if self._fh is None:
                    raise ValueError(f"{self.path}: ephemeris file is closed")
                self._fh.seek(self._data0 + seg.offset)
                blob = self._fh.read(seg.nbytes)
                if len(blob) != seg.nbytes:
                    raise CorruptData(f"{self.path}: truncated data for {seg.name}")
                ints = _heph.decode_body(blob, seg.nslices, seg.n, seg.delta, seg.nchan,
                                         seg.crc32, seg.raw_len)
                coef = ints.astype(np.float64) * seg.q
                if not np.isfinite(coef).all():
                    raise CorruptData(f"{self.path}: non-finite coefficients for {seg.name}")
                seg.coef = coef
                if seg.counted and self._pending > 0:
                    self._pending -= 1
                    if self._pending == 0:
                        self._close_locked()
            return seg.coef

    def channels(self, seg: _Segment, jd, anchor=None):
        """Chebyshev channels at jd, using the slices that cover `anchor`
        (default: jd itself)."""
        L = seg.L
        rel = (jd - self.grid0) / L - seg.i0
        rel_a = rel if anchor is None else (anchor - self.grid0) / L - seg.i0
        # clip in float64 before casting (no undefined int64 conversion)
        idx = np.clip(np.floor(rel_a), 0.0, float(seg.nslices - 1)).astype(np.int64)
        x = 2.0 * (rel - idx) - 1.0
        # anchored evaluation may legitimately step 2|jd-anchor|/L past the slice,
        # capped at MAX_ANCHOR_SLIP so tiny L or distant anchors cannot extrapolate
        slip = 0.0 if anchor is None else 2.0 * np.abs(jd - anchor) / L
        if anchor is not None and not np.all(slip <= MAX_ANCHOR_SLIP):
            raise ValueError(
                f"{seg.name}: |jd - anchor| exceeds {0.5 * MAX_ANCHOR_SLIP:g} * L (L={L:g} d)"
            )
        if not (np.all(np.isfinite(x)) and np.all(np.abs(x) <= 1.0 + slip + X_TOL)):
            raise CorruptData(f"{self.path}: {seg.name} evaluated outside its slices")
        c = self._coefs(seg)[idx]  # (N, chan, n+1)
        n = c.shape[2] - 1
        T = np.empty((n + 1, x.size))
        T[0] = 1.0
        if n:
            T[1] = x
        for k in range(2, n + 1):
            T[k] = 2 * x * T[k - 1] - T[k - 2]
        return np.einsum("nck,kn->cn", c, T)

    def elem_pos(self, seg: _Segment, jd, anchor=None):
        b = seg.body
        el = self.channels(seg, jd, anchor) / np.asarray(b["scale"])[:, None]
        el[5] += b["L0"] + b["nmot"] * (jd - b["t0"])
        try:
            return E.to_position(el)
        except ValueError as e:
            raise CorruptData(f"{self.path}: {seg.name}: {e}") from None


def _merge(spans):
    out = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def _intersect(a, b):
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo < hi:
            out.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


class Ephemeris:
    def __init__(self, *paths):
        files = []
        for p in paths:
            if os.path.isdir(p):
                files += sorted(os.path.join(p, f) for f in os.listdir(p)
                                if f.endswith(".heph") and os.path.isfile(os.path.join(p, f)))
            else:
                files.append(p)
        if not files:
            raise FileNotFoundError("no .heph files given")
        self.files = []
        try:
            for f in files:
                self.files.append(_File(f))
            self._route = {}  # body -> [(lo, hi, file, seg)]
            for file_idx, f in enumerate(self.files):
                for seg in f.segments:
                    lo, hi = seg.span
                    self._route.setdefault(seg.name, []).append((lo, hi, f, seg, file_idx))
            for name, raw_routes in self._route.items():
                # Priority: earliest parent body start, widest parent span (core beats lite),
                # deterministic file order, chunk order.
                raw_routes.sort(
                    key=lambda r: (
                        r[3].parent_lo,
                        -r[3].parent_width,
                        r[4],
                        r[0],
                    )
                )
                covered: list[tuple[float, float]] = []
                ordered = []
                for lo, hi, f, seg, _ in raw_routes:
                    shadowed = any(clo <= lo and hi <= chi for clo, chi in covered)
                    if not shadowed:
                        seg.counted = True
                        f._pending += 1
                        covered = _merge(covered + [(lo, hi)])
                    ordered.append((lo, hi, f, seg))
                self._route[name] = ordered
            # every constant shared between files must agree (EMRAT, AU, CLIGHT, GMS, ...)
            self.constants = {}
            for f in self.files:
                for k, v in f.header.get("constants", {}).items():
                    if self.constants.setdefault(k, v) != v:
                        raise FormatError(f"loaded files disagree on {k}: {self.constants[k]} vs {v}")
            for f in self.files:
                if f._pending == 0:
                    f.close()
        except BaseException:
            self.close()
            raise
        self.emrat = self.constants.get("EMRAT")
        self.au = self.constants.get("AU", AU)
        self.clight = self.constants.get("CLIGHT", CLIGHT)

    def close(self):
        for f in self.files:
            f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # ---- metadata --------------------------------------------------------
    @property
    def bodies(self):
        b = set(self._route)
        if self._has_earth:
            b.add("earth")
        return sorted(b)

    @property
    def _has_earth(self):
        return "emb" in self._route and "moon" in self._route and self.emrat is not None

    def coverage(self, body):
        """Merged, gap-aware [(jd_start, jd_end), ...] over which `body` is
        available. "earth" needs both the Earth-Moon barycentre and the Moon."""
        if body == "earth":
            if not self._has_earth:
                return []
            return _intersect(self.coverage("emb"), self.coverage("moon"))
        return _merge((lo, hi) for lo, hi, _, _ in self._route.get(body, []))

    def body_info(self, body):
        """Header entries of `body` in each loaded file (incl. precise_span /
        usable_span for chaos-limited small bodies and `chunks` for HEPH2)."""
        out = []
        seen = set()
        for _, _, f, _ in self._route.get(body, []):
            if id(f) in seen:
                continue
            seen.add(id(f))
            out.append(dict(f.bodies[body], file=f.path))
        return out

    @property
    def span(self):
        """Overall (first, last) coverage of the Sun."""
        c = self.coverage("sun")
        return (c[0][0], c[-1][1]) if c else (None, None)

    # ---- evaluation --------------------------------------------------------
    def _dispatch(self, name, jd, anchor, fn):
        """fn(file, seg, jd_subset, anchor_subset) for each segment covering
        part of `anchor` (routing is by anchor; evaluation at jd)."""
        if name not in self._route:
            raise KeyError(f"unknown body {name!r}; loaded: {', '.join(self.bodies)}")
        out = np.empty((3, jd.size))
        todo = np.ones(jd.size, bool)
        for lo, hi, f, seg in self._route[name]:
            if not seg.counted:
                continue
            m = todo & (anchor >= lo) & (anchor <= hi)
            if m.any():
                out[:, m] = fn(f, seg, jd[m], anchor[m])
                todo &= ~m
            if not todo.any():
                return out
        bad = anchor[todo]
        raise OutOfRange(f"{name}: JD {bad.min()}..{bad.max()} not covered by loaded files "
                         f"(coverage {self.coverage(name)})")

    def _moon_geo(self, jd, anchor):
        def fn(f, seg, j, a):
            if seg.frame != "geo":
                raise FormatError(f"{f.path}: moon must be stored geocentric")
            return f.channels(seg, j, a)
        return self._dispatch("moon", jd, anchor, fn)

    def _bary(self, body, jd, anchor, depth=0):
        if depth > MAX_FRAME_DEPTH:
            raise FormatError("frame references nest too deeply (cycle?)")
        if body in ("earth", "moon"):
            if not self._has_earth:
                raise KeyError("earth/moon need emb, moon and EMRAT (a planets file)")
            emb = self._bary("emb", jd, anchor, depth + 1)
            geo = self._moon_geo(jd, anchor)
            k = 1.0 / (1.0 + self.emrat)
            return emb - geo * k if body == "earth" else emb + geo * (1 - k)

        def fn(f, seg, j, a):
            fr = seg.frame
            if fr == "ssb":
                return f.channels(seg, j, a)
            if fr == "helio":
                return f.channels(seg, j, a) + self._bary("sun", j, a, depth + 1)
            if fr == "elem":
                return f.elem_pos(seg, j, a) + self._bary("sun", j, a, depth + 1)
            raise FormatError(f"{seg.name}: frame {fr} has no barycentric form")
        return self._dispatch(body, jd, anchor, fn)

    def position(self, body, jd, center="ssb", anchor=None):
        """Geometric position (km, ICRF) of `body` relative to `center`
        ("ssb", "sun", "earth" or any body) at TDB jd. `anchor` (advanced):
        evaluate with the slices that cover these dates instead of jd's."""
        scalar = np.ndim(jd) == 0
        jd = np.atleast_1d(np.asarray(jd, dtype=float))
        if jd.ndim != 1:
            raise ValueError("jd must be a scalar or 1D array")
        if not np.isfinite(jd).all():
            raise ValueError("jd must be finite")
        anchor = jd if anchor is None else np.broadcast_to(np.asarray(anchor, float), jd.shape)
        if not np.isfinite(anchor).all():
            raise ValueError("anchor must be finite")
        if body == "moon" and center == "earth":     # stored directly: needs no emb/EMRAT
            if "moon" not in self._route:
                raise KeyError("moon is not loaded")
            p = self._moon_geo(jd, anchor)
        elif center in ("ssb", None):
            p = self._bary(body, jd, anchor)
        else:
            p = self._bary(body, jd, anchor) - self._bary(center, jd, anchor)
        if not np.isfinite(p).all():
            raise CorruptData(f"non-finite position for {body}")
        return p[:, 0] if scalar else p

    def state(self, body, jd, center="ssb", h=1e-3, anchor=None):
        """(position km, velocity km/day). The velocity is a centred difference
        evaluated within the same slices as `jd` (see module docstring)."""
        if not (np.isfinite(h) and 0.0 < h <= MAX_STEP_DAYS):
            raise ValueError(f"h must be in (0, {MAX_STEP_DAYS}] days")
        scalar = np.ndim(jd) == 0
        jd = np.atleast_1d(np.asarray(jd, dtype=float))
        anc = jd if anchor is None else anchor
        p = self.position(body, jd, center, anchor=anc)
        v = (self.position(body, jd + h, center, anchor=anc) -
             self.position(body, jd - h, center, anchor=anc)) / (2 * h)
        if not np.isfinite(v).all():
            raise CorruptData(f"non-finite velocity for {body}")
        return (p[:, 0], v[:, 0]) if scalar else (p, v)
