"""Reference positions straight from JPL SPK files (the 'truth' our compressed
files are measured against). Positions in km, ICRF/J2000 equatorial axes,
time argument TDB Julian date."""
from __future__ import annotations

import numpy as np
from jplephem.spk import SPK

ARCSEC = np.pi / 180 / 3600


class Truth:
    def __init__(self, *paths):
        self.kernels = [SPK.open(p) for p in paths]
        self.seg = {}
        for k in self.kernels:
            for s in k.segments:
                self.seg.setdefault((s.center, s.target), []).append(s)
        c = self.kernels[0].comments()
        if "EMRAT" in c:  # planetary kernels; small-body kernels lack these
            self.emrat = float(c.split("EMRAT")[1].split()[0].replace("D", "E"))
            self.au = float(c.split("\nAU ")[1].split()[0].replace("D", "E"))
        self.span = (min(s.start_jd for v in self.seg.values() for s in v),
                     max(s.end_jd for v in self.seg.values() for s in v))

    def close(self):
        for k in self.kernels:
            k.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def body_span(self, center, target):
        segs = self.seg[(center, target)]
        return (min(s.start_jd for s in segs), max(s.end_jd for s in segs))

    def raw(self, center, target, jd):
        jd = np.atleast_1d(np.asarray(jd, float))
        if not np.isfinite(jd).all():
            raise ValueError("jd must be finite")
        out = np.empty((3, jd.size))
        done = np.zeros(jd.size, bool)
        for s in self.seg[(center, target)]:
            m = (~done) & (jd >= s.start_jd) & (jd <= s.end_jd)
            if m.any():
                out[:, m] = s.compute(jd[m])
                done |= m
        if not done.all():
            raise ValueError("date outside kernel coverage")
        return out

    def raw_pv(self, center, target, jd):
        jd = np.atleast_1d(np.asarray(jd, float))
        if not np.isfinite(jd).all():
            raise ValueError("jd must be finite")
        p, v = np.empty((3, jd.size)), np.empty((3, jd.size))
        done = np.zeros(jd.size, bool)
        for s in self.seg[(center, target)]:
            m = (~done) & (jd >= s.start_jd) & (jd <= s.end_jd)
            if m.any():
                p[:, m], v[:, m] = s.compute_and_differentiate(jd[m])
                done |= m
        if not done.all():
            raise ValueError("date outside kernel coverage")
        return p, v

    def ssb(self, body, jd):
        """Barycentric position of a NAIF body: 1-9 barycentres, 10 Sun,
        3 EMB, 199/299 Mercury/Venus (identical to their barycentres)."""
        if body in (199, 299):
            body //= 100
        return self.raw(0, body, jd)

    def moon_geo(self, jd):
        return self.raw(3, 301, jd) - self.raw(3, 399, jd)

    def helio(self, body, jd):
        return self.ssb(body, jd) - self.raw(0, 10, jd)

    def helio_pv(self, body, jd):
        if body in (199, 299):
            body //= 100
        p, v = self.raw_pv(0, body, jd)
        ps, vs = self.raw_pv(0, 10, jd)
        return p - ps, v - vs

    def earth(self, jd):
        return self.raw(0, 3, jd) + self.raw(3, 399, jd)
