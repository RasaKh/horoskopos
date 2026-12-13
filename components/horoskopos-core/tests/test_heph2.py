# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Unit tests for HEPH2 encoding, chunking, routing, and Kepler solver."""
from __future__ import annotations

import copy
import json
import struct

import numpy as np
import pytest

from horoskopos_core import CorruptData, Ephemeris, FormatError, _elements, _heph


def _make_cheb_slices(ns: int, L: float, q: float, freq: float, amp: float, degree: int = 8) -> np.ndarray:
    nodes = np.cos(np.pi * (np.arange(degree + 1) + 0.5) / (degree + 1))
    T = np.cos(np.outer(np.arange(degree + 1), np.arccos(nodes)))
    ints = np.zeros((ns, 3, degree + 1), dtype=np.int64)
    for s in range(ns):
        t = (s + 0.5) * L + 0.5 * L * nodes
        vals = np.vstack([amp * np.cos(freq * t), amp * np.sin(freq * t), 0.1 * amp * np.sin(2.0 * freq * t)])
        coefs = (2.0 / (degree + 1)) * (vals @ T.T)
        coefs[:, 0] *= 0.5
        ints[s] = np.round(coefs / q).astype(np.int64)
    return ints


def test_kepler_high_eccentricity_convergence():
    for e in (0.0, 0.5, 0.85, 0.99, 0.999):
        for varpi in (0.0, 1.2, np.pi):
            lams = np.array([-100.0, -1e-4, 0.0, 1e-6, 1e-4, 1.0, np.pi, 2 * np.pi - 1e-5])
            el = np.array([
                np.full_like(lams, 50.0 * 1.5e8),
                np.full_like(lams, e * np.sin(varpi)),
                np.full_like(lams, e * np.cos(varpi)),
                np.full_like(lams, 0.1),
                np.full_like(lams, -0.2),
                lams,
            ])
            r = _elements.to_position(el)
            assert r.shape == (3, lams.size)
            assert np.all(np.isfinite(r))


def test_heph2_selective_lazy_decode_and_parity(tmp_path):
    grid0, L_moon, ns_moon, L_emb, ns_emb, q = 2451545.0, 4.0, 100, 20.0, 20, 1e-4
    span = [grid0, grid0 + 400.0]
    moon_ints = _make_cheb_slices(ns_moon, L_moon, q, 2 * np.pi / 27.32166, 384400.0)
    emb_ints = _make_cheb_slices(ns_emb, L_emb, q, 2 * np.pi / 365.256, 1.496e8)
    sun_ints = _make_cheb_slices(ns_emb, L_emb, q, 2 * np.pi / 4332.0, 7e5)

    ch_sun, b_sun, r_sun = _heph.encode_body_chunks(sun_ints, True, 0, L_emb, grid0, slices_per_chunk=ns_emb)
    ch_emb, b_emb, r_emb = _heph.encode_body_chunks(emb_ints, True, 0, L_emb, grid0, slices_per_chunk=ns_emb)
    ch_moon1, b_moon1, r_moon1 = _heph.encode_body_chunks(moon_ints, True, 0, L_moon, grid0, slices_per_chunk=ns_moon)

    p1 = tmp_path / "single.heph"
    hdr1 = {
        "grid0": grid0,
        "span": span,
        "constants": {"EMRAT": 81.300568},
        "bodies": [
            {"name": "sun", "id": 10, "frame": "ssb", "n": 8, "nchan": 3, "L": L_emb, "q": q, "delta": True, "chunks": ch_sun},
            {"name": "emb", "id": 3, "frame": "ssb", "n": 8, "nchan": 3, "L": L_emb, "q": q, "delta": True, "chunks": ch_emb},
            {"name": "moon", "id": 301, "frame": "geo", "n": 8, "nchan": 3, "L": L_moon, "q": q, "delta": True, "chunks": ch_moon1},
        ],
    }
    _heph.write(p1, hdr1, [*b_sun, *b_emb, *b_moon1], [*r_sun, *r_emb, *r_moon1])
    assert hdr1["format"] == "HEPH2"

    p2 = tmp_path / "chunked.heph"
    chunks, blobs, rlens = _heph.encode_body_chunks(moon_ints, True, 0, L_moon, grid0, slices_per_chunk=25)
    hdr2 = {
        "grid0": grid0,
        "span": span,
        "constants": {"EMRAT": 81.300568},
        "bodies": [
            {"name": "sun", "id": 10, "frame": "ssb", "n": 8, "nchan": 3, "L": L_emb, "q": q, "delta": True, "chunks": copy.deepcopy(ch_sun)},
            {"name": "emb", "id": 3, "frame": "ssb", "n": 8, "nchan": 3, "L": L_emb, "q": q, "delta": True, "chunks": copy.deepcopy(ch_emb)},
            {"name": "moon", "id": 301, "frame": "geo", "n": 8, "nchan": 3, "L": L_moon, "q": q, "delta": True, "chunks": chunks},
        ],
    }
    _heph.write(p2, hdr2, [*b_sun, *b_emb, *blobs], [*r_sun, *r_emb, *rlens])
    assert hdr2["format"] == "HEPH2"

    with Ephemeris(p1) as e1, Ephemeris(p2) as e2:
        _ = e2.position("moon", grid0 + 150.0, center="earth")
        moon_segs = [s for s in e2.files[0].segments if s.name == "moon"]
        assert [s.coef is not None for s in moon_segs] == [False, True, False, False]

        for jd in (grid0, grid0 + 50.0, grid0 + 150.0, grid0 + 350.0, grid0 + 400.0):
            pos1, vel1 = e1.state("moon", jd, center="earth")
            pos2, vel2 = e2.state("moon", jd, center="earth")
            assert np.allclose(pos1, pos2, rtol=0, atol=1e-12)
            assert np.allclose(vel1, vel2, rtol=0, atol=1e-12)

        # Excess anchor slip raises ValueError (not CorruptData)
        with pytest.raises(ValueError) as exc:
            e2.position("moon", grid0 + 152.0, center="earth", anchor=grid0 + 150.0)
        assert not isinstance(exc.value, CorruptData)

        # 2D input raises clear ValueError
        with pytest.raises(ValueError, match="1D"):
            e2.position("moon", np.array([[grid0 + 10.0]]), center="earth")


def test_core_shadows_lite_and_decodes_lazily(tmp_path):
    grid0, L = 0.0, 10.0

    def mk(path, i0, ns, tag, chunk_slices):
        ints = np.zeros((ns, 3, 2), dtype=np.int64)
        ints[:, 0, 0] = tag
        span = [i0 * L, (i0 + ns) * L]
        ch, bl, rl = _heph.encode_body_chunks(ints, True, i0, L, grid0, slices_per_chunk=chunk_slices)
        body = {"name": "moon", "id": 301, "frame": "geo", "n": 1, "nchan": 3, "L": L, "q": 1.0, "delta": True, "chunks": ch}
        _heph.write(path, {"grid0": grid0, "span": span, "bodies": [body]}, bl, rl)

    lite = tmp_path / "lite.heph"
    core = tmp_path / "core.heph"
    mk(lite, 150, 100, tag=1000, chunk_slices=100)
    mk(core, 0, 300, tag=2000, chunk_slices=10)

    with Ephemeris(lite, core) as e:
        assert e.files[0]._fh is None
        assert e.position("moon", 2000.0, center="earth")[0] == 2000.0
        assert sum(s.coef is not None for s in e.files[1].segments) == 1


def test_heph2_invalid_headers_rejected(tmp_path):
    grid0, L, ns = 0.0, 10.0, 20
    ints = np.zeros((ns, 3, 2), dtype=np.int64)
    chunks, blobs, rlens = _heph.encode_body_chunks(ints, True, 0, L, grid0, slices_per_chunk=10)
    p = tmp_path / "ok.heph"
    _heph.write(p, {"grid0": grid0, "span": [0.0, 200.0], "bodies": [
        {"name": "moon", "id": 301, "frame": "geo", "n": 1, "nchan": 3, "L": L, "q": 1.0, "delta": True, "chunks": chunks}
    ]}, blobs, rlens)
    raw = p.read_bytes()
    hl = struct.unpack("<I", raw[4:8])[0]
    hdr = json.loads(raw[8:8 + hl].decode())
    data = raw[8 + hl:]

    def check_bad(mut_hdr):
        bad = tmp_path / "bad.heph"
        hb = json.dumps(mut_hdr, separators=(",", ":")).encode()
        bad.write_bytes(b"HEPH" + struct.pack("<I", len(hb)) + hb + data)
        with pytest.raises(FormatError):
            Ephemeris(bad)

    h1 = copy.deepcopy(hdr); h1["format"] = "HEPH1"; check_bad(h1)
    h2 = copy.deepcopy(hdr); h2["bodies"][0]["i0"] = 0; check_bad(h2)
    h3 = copy.deepcopy(hdr); h3["bodies"][0]["chunks"][1]["span"][0] -= 1.0; check_bad(h3)
    h4 = copy.deepcopy(hdr)
    first_ch = h4["bodies"][0].pop("chunks")[0]
    h4["bodies"][0].update({k: first_ch[k] for k in ("i0", "nslices", "offset", "nbytes")})
    check_bad(h4)
    h5 = copy.deepcopy(hdr); h5["bodies"][0]["chunks"] = []; check_bad(h5)
    h6 = copy.deepcopy(hdr); h6["bodies"][0]["chunks"][0].pop("span"); check_bad(h6)
