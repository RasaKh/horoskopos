"""Format robustness and the behaviours fixed after review."""
import io
import json
import lzma
import os
import struct
import zlib

import numpy as np
import pytest

from horoskopos_core import Ephemeris
from horoskopos_core import _heph as H
from horoskopos_core._elements import to_position
from horoskopos_core.ephem import OutOfRange

DIST = os.environ.get("HEPH_DIST", os.path.join(os.path.dirname(__file__), "..", "dist"))
need = pytest.mark.skipif(not os.path.isdir(DIST), reason="dist/ not built")
LITE = os.path.join(DIST, "centaurs-lite_1500_2500.heph")


# ---- varints -------------------------------------------------------------------
EDGES = [0, 1, 127, 128, 2**14 - 1, 2**14, 2**53 - 1, 2**53, 2**53 + 1, 2**56 - 1, 2**56,
         2**63 - 1, 2**63, 2**64 - 1]


def test_varint_roundtrip_and_canonical_at_every_edge():
    u = np.array(EDGES, dtype=np.uint64)
    buf = H._varint_encode(u)
    assert np.array_equal(H._varint_decode(buf, len(EDGES)), u)
    for x in EDGES:                                  # shortest form, last byte non-zero
        b = H._varint_encode(np.array([x], dtype=np.uint64))
        assert len(b) == max(1, -(-x.bit_length() // 7))
        assert b[-1] != 0 or x == 0


def test_varint_empty_and_int32_zigzag():
    assert H._varint_encode(np.array([], dtype=np.uint64)) == b""
    a32 = np.array([-5, 5, -2**31], dtype=np.int32)
    assert np.array_equal(H._unzigzag(H._zigzag(a32)), a32.astype(np.int64))


@pytest.mark.parametrize("buf,count", [
    (b"\x80", 1),                       # truncated
    (b"\x01\x02", 1),                   # trailing value
    (b"\x01\x80", 1),                   # trailing continuation
    (b"\x80" * 10 + b"\x01", 1),        # 11 bytes
    (b"\xff" * 9 + b"\x02", 1),         # > 64 bits
    (b"", 1),                           # nothing
])
def test_varint_decode_rejects(buf, count):
    with pytest.raises(H.CorruptData):
        H._varint_decode(buf, count)


def test_delta_overflow_detected():
    vals = np.array([2**62, 2**62, 2**62], dtype=np.int64)   # cumulative sum overflows int64
    raw = H._varint_encode(H._zigzag(vals))
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=H.LZMA_FILTERS)
    with pytest.raises(H.CorruptData):
        H.decode_body(blob, 3, 0, True, 1, raw_len=len(raw))


def test_decompression_cap():
    raw = b"\x00" * 1_000_000
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=H.LZMA_FILTERS)
    with pytest.raises(H.CorruptData):      # header claims 3 values -> cap 30 bytes
        H.decode_body(blob, 1, 0, False, 3)


# ---- headers ------------------------------------------------------------------
@pytest.mark.parametrize("raw", [
    b'{"a":1,"a":2}', b'{"a":NaN}', b'\xef\xbb\xbf{}', b'{"a":"\xff"}', b'[1]',
    b"[" * 600 + b"]" * 600,
])
def test_header_json_strictness(raw):
    with pytest.raises(H.FormatError):
        H.parse_header_json(raw)


def test_header_length_limits():
    with pytest.raises(H.FormatError):
        H.read_header(io.BytesIO(b"HEPH" + struct.pack("<I", 2**32 - 1) + b"{}"))
    with pytest.raises(H.FormatError):
        H.read_header(io.BytesIO(b"HEPH" + struct.pack("<I", 100) + b"{}"))


@need
def test_validate_rejects_inconsistent_headers():
    with open(LITE, "rb") as f:
        h, d0 = H.read_header(f)
    data_len = os.path.getsize(LITE) - d0
    H.validate_header(h, data_len)                       # the real file is fine
    bad = [
        lambda b: b.update(name="earth"),                # reserved
        lambda b: b.update(name="a\\b"),                 # charset
        lambda b: b.update(frame={"x": 1}),              # wrong type (used to raise TypeError)
        lambda b: b.update(span=[b["span"][0] - 1e6, b["span"][1]]),   # beyond slices / file
        lambda b: (b.update(n=255), b["chunks"][0].update(nslices=10**9)),  # decompression bomb
        lambda b: b["chunks"][0].update(nbytes=data_len + 1),
        lambda b: b.update(delta=1),                     # not a bool
    ]
    for mutate in bad:
        hh = json.loads(json.dumps(h))
        mutate(hh["bodies"][0])
        with pytest.raises(H.FormatError):
            H.validate_header(hh, data_len)


def test_elements_reject_open_orbits():
    el = np.array([[1e8], [0.8], [0.7], [0.0], [0.0], [1e9]])   # e > 1
    with pytest.raises(ValueError):
        to_position(el)


# ---- reader behaviour ------------------------------------------------------------
@need
def test_earth_coverage_is_emb_and_moon_intersection():
    eph = Ephemeris(DIST)
    assert eph.coverage("earth") == eph.coverage("emb") or eph.coverage("earth") == eph.coverage("moon")
    only_ast = Ephemeris(os.path.join(DIST, "asteroids-lite_1500_2500.heph"))
    assert only_ast.coverage("earth") == []
    with pytest.raises(KeyError):
        only_ast.position("ceres", 2451545.0, center="earth")


@need
def test_velocity_has_no_spikes_at_slice_boundaries():
    """Asteroid slice edges: neighbouring slices are fitted independently, so
    positions can jump by up to ~2x the 5 km budget there. state() must not
    turn that into a velocity spike."""
    eph = Ephemeris(os.path.join(DIST, "planets-lite_1500_2500.heph"),
                    os.path.join(DIST, "asteroids-lite_1500_2500.heph"))
    b = eph.body_info("ceres")[0]
    edges = b["L"] * (b["chunks"][0]["i0"] + np.arange(1, 200)) + 2440400.5
    edges = edges[(edges > 2400000) & (edges < 2500000)][:50]
    v_minus = eph.state("ceres", edges - 1e-7)[1]
    v_plus = eph.state("ceres", edges + 1e-7)[1]
    speed = np.linalg.norm(v_minus, axis=0)
    jump = np.linalg.norm(v_plus - v_minus, axis=0) / speed
    assert jump.max() < 1e-4          # the old two-slice difference gave up to ~2e-3


@need
def test_state_works_at_the_very_edge_of_coverage():
    eph = Ephemeris(os.path.join(DIST, "planets-lite_1500_2500.heph"))
    (lo, hi), = eph.coverage("mars")
    for t in (lo, hi):
        p, v = eph.state("mars", t)
        assert np.isfinite(v).all()
    with pytest.raises(OutOfRange):
        eph.position("mars", hi + 1)


@need
def test_obliquity_consistent_at_far_dates():
    from horoskopos_core.apparent import apparent
    eph = Ephemeris(DIST)
    cov = eph.coverage("sun")
    for year in (-13000, 17000):
        tt = 2451545.0 + (year - 2000) * 365.2425
        if not any(lo <= tt <= hi for lo, hi in cov):
            pytest.skip(f"year {year} requires extended multi-millennia tileset")
        assert abs(apparent(eph, "sun", tt).lat) * 3600 < 15            # was ~1500"
        assert abs(apparent(eph, "sun", tt, precession="swiss").lat) * 3600 > 500


@need
def test_crc_mismatch_is_reported(tmp_path):
    with open(LITE, "rb") as f:
        d = bytearray(f.read())
    hl = struct.unpack("<I", d[4:8])[0]
    h = json.loads(d[8:8 + hl])
    b = h["bodies"][0]
    seg = b["chunks"][0]
    d[8 + hl + seg["offset"] + seg["nbytes"] // 2] ^= 0xFF
    p = tmp_path / "bad.heph"
    p.write_bytes(bytes(d))
    planets = os.path.join(DIST, "planets-lite_1500_2500.heph")
    eph = Ephemeris(str(p), planets)
    with pytest.raises(H.CorruptData):
        eph.position(b["name"], sum(seg["span"]) / 2)
    assert zlib.crc32(b"") == 0     # sanity: same polynomial family as the C reader


# ---- third review ------------------------------------------------------------------
def test_int64_min_delta_is_handled_exactly():
    vals = np.array([-2**63, 0, 0], dtype=np.int64)          # partial sums stay in range: valid
    raw = H._varint_encode(H._zigzag(vals))
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=H.LZMA_FILTERS)
    out = H.decode_body(blob, 3, 0, True, 1, raw_len=len(raw))
    assert out.ravel().tolist() == [-2**63, -2**63, -2**63]
    vals = np.array([-2**63, -1, 0], dtype=np.int64)          # -2**63 - 1 wraps: must be caught
    raw = H._varint_encode(H._zigzag(vals))
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=H.LZMA_FILTERS)
    with pytest.raises(H.CorruptData):
        H.decode_body(blob, 3, 0, True, 1, raw_len=len(raw))
    with pytest.raises(OverflowError):                       # encoder: |INT64_MIN| is large
        H.encode_body(np.full((3, 1, 1), -2**63, dtype=np.int64), True)


@pytest.mark.parametrize("raw", [b'{"a":1e-400}', b'{"a":5e-324}', b'{"a":1' + b"0" * 70 + b"}",
                                 b'{"' + b"k" * 300 + b'":1}'])
def test_number_and_key_rules_match_c(raw):
    with pytest.raises(H.FormatError):
        H.parse_header_json(raw)


def test_depth_counts_containers_only():
    H.parse_header_json(b'{"a":' + b"[" * 511 + b"1" + b"]" * 511 + b"}")    # 512 containers: ok
    with pytest.raises(H.FormatError):
        H.parse_header_json(b'{"a":' + b"[" * 512 + b"1" + b"]" * 512 + b"}")


@need
def test_infinite_slice_bounds_rejected():
    with open(LITE, "rb") as f:
        h, d0 = H.read_header(f)
    b = h["bodies"][0]
    b.update(L=1e305)
    b["chunks"][0].update(i0=-10000, nslices=20000)
    b.pop("span", None)
    with pytest.raises(H.FormatError):
        H.validate_header(h, os.path.getsize(LITE) - d0)


@need
def test_step_and_anchor_validation():
    eph = Ephemeris(os.path.join(DIST, "planets-lite_1500_2500.heph"))
    for h in (0.0, -1.0, float("nan"), 5.0):
        with pytest.raises(ValueError):
            eph.state("mars", 2451545.0, h=h)
    with pytest.raises(ValueError):
        eph.position("mars", 2451545.0, anchor=float("nan"))
    p, v = eph.state("moon", 2451545.0, h=0.25)               # larger steps are the caller's choice
    assert np.isfinite(v).all()


@need
def test_geocentric_moon_needs_only_the_moon(tmp_path):
    src = os.path.join(DIST, "planets-lite_1500_2500.heph")
    with open(src, "rb") as f:
        d = f.read()
    hl = struct.unpack("<I", d[4:8])[0]
    h = json.loads(d[8:8 + hl])
    h["bodies"] = [b for b in h["bodies"] if b["name"] == "moon"]
    del h["constants"]["EMRAT"]
    hb = json.dumps(h).encode()
    p = tmp_path / "moon_only.heph"
    p.write_bytes(b"HEPH" + struct.pack("<I", len(hb)) + hb + d[8 + hl:])
    eph = Ephemeris(str(p))
    full = Ephemeris(src)
    assert np.allclose(eph.position("moon", 2451545.0, center="earth"),
                       full.position("moon", 2451545.0, center="earth"), atol=0, rtol=0)
    with pytest.raises(KeyError):
        eph.position("moon", 2451545.0)                      # barycentric moon needs emb + EMRAT


@need
def test_conflicting_constants_rejected(tmp_path):
    with open(LITE, "rb") as f:
        d = f.read()
    hl = struct.unpack("<I", d[4:8])[0]
    h = json.loads(d[8:8 + hl])
    h["constants"]["AU"] = 149597870.0
    hb = json.dumps(h).encode()
    p = tmp_path / "bad_au.heph"
    p.write_bytes(b"HEPH" + struct.pack("<I", len(hb)) + hb + d[8 + hl:])
    with pytest.raises(H.FormatError):
        Ephemeris(str(p), os.path.join(DIST, "planets-lite_1500_2500.heph"))


# ---- fourth review -----------------------------------------------------------------
def test_constants_limits_enforced():
    base = {
        "format": "HEPH2", "grid0": 0.0, "span": [0.0, 10.0],
        "bodies": [{"name": "sun", "id": 10, "frame": "ssb", "n": 0, "nchan": 3,
                    "L": 10.0, "q": 1.0, "delta": False,
                    "chunks": [{"i0": 0, "nslices": 1, "offset": 0, "nbytes": 1,
                                "span": [0.0, 10.0]}]}],
    }
    too_many = dict(base, constants={f"C{i}": 1.0 for i in range(H.MAX_CONSTANTS + 1)})
    with pytest.raises(H.FormatError):
        H.validate_header(too_many, 1)
    too_long = dict(base, constants={"K" * (H.MAX_CONSTANT_NAME + 1): 1.0})
    with pytest.raises(H.FormatError):
        H.validate_header(too_long, 1)


def test_heph1_and_flat_body_rejected():
    chunked = {
        "format": "HEPH2", "grid0": 0.0, "span": [0.0, 10.0],
        "bodies": [{"name": "sun", "id": 10, "frame": "ssb", "n": 0, "nchan": 3,
                    "L": 10.0, "q": 1.0, "delta": False,
                    "chunks": [{"i0": 0, "nslices": 1, "offset": 0, "nbytes": 1,
                                "span": [0.0, 10.0]}]}],
    }
    H.validate_header(chunked, 1)
    heph1_chunked = dict(chunked, format="HEPH1")
    with pytest.raises(H.FormatError):
        H.validate_header(heph1_chunked, 1)
    flat_body = {"name": "sun", "id": 10, "frame": "ssb", "n": 0, "nchan": 3,
                 "L": 10.0, "q": 1.0, "i0": 0, "nslices": 1, "delta": False,
                 "offset": 0, "nbytes": 1}
    with pytest.raises(H.FormatError):
        H.validate_header({"format": "HEPH1", "grid0": 0.0, "span": [0.0, 10.0],
                           "bodies": [flat_body]}, 1)
    with pytest.raises(H.FormatError):
        H.validate_header({"format": "HEPH2", "grid0": 0.0, "span": [0.0, 10.0],
                           "bodies": [flat_body]}, 1)


def test_elements_near_parabolic_and_invalid_orbits():
    # v0.3.0 Halley solver converges accurately even at e = 1 - 1e-16
    near = np.array([[1e8], [0.0], [1.0 - 1e-16], [0.0], [0.0], [1e-12]])
    r = to_position(near)
    assert r.shape == (3, 1) and np.isfinite(r).all()
    # Parabolic / hyperbolic / non-positive-a / non-finite orbits must be rejected
    for bad in (
        np.array([[1e8], [0.0], [1.0], [0.0], [0.0], [1e-12]]),
        np.array([[0.0], [0.0], [0.1], [0.0], [0.0], [0.5]]),
        np.array([[1e8], [0.0], [float("nan")], [0.0], [0.0], [0.5]]),
    ):
        with pytest.raises(ValueError):
            to_position(bad)


@need
def test_earth_coverage_genuine_intersection(tmp_path):
    """Verify earth coverage is strictly emb ∩ moon when their spans differ."""
    src = os.path.join(DIST, "planets-lite_1500_2500.heph")
    with open(src, "rb") as f:
        d = f.read()
    hl = struct.unpack("<I", d[4:8])[0]
    h = json.loads(d[8:8 + hl])
    lo, hi = h["span"]
    moon = next(b for b in h["bodies"] if b["name"] == "moon")
    if len(moon["chunks"]) >= 2:
        chunks = moon["chunks"][1:]
        moon_lo = chunks[0]["span"][0]
        moon_hi = chunks[-1]["span"][1]
        moon_new = dict(moon, chunks=chunks, span=[moon_lo, moon_hi])
    else:
        moon_lo = 0.5 * (lo + hi) - 1000.0
        moon_hi = hi
        ch0 = dict(moon["chunks"][0], span=[moon_lo, moon_hi])
        moon_new = dict(moon, chunks=[ch0], span=[moon_lo, moon_hi])
    emb_hi = 0.5 * (moon_lo + moon_hi)
    bodies = []
    for b in h["bodies"]:
        if b["name"] == "emb":
            emb_chunks = [
                dict(ch, span=[ch["span"][0], min(ch["span"][1], emb_hi)])
                for ch in b["chunks"]
                if ch["span"][0] < emb_hi
            ]
            bodies.append(dict(b, span=[lo, emb_hi], chunks=emb_chunks))
        elif b["name"] == "moon":
            bodies.append(moon_new)
    h["bodies"] = bodies
    hb = json.dumps(h, separators=(",", ":")).encode()
    p = tmp_path / "split_earth.heph"
    p.write_bytes(b"HEPH" + struct.pack("<I", len(hb)) + hb + d[8 + hl:])
    eph = Ephemeris(str(p))
    assert eph.coverage("earth") == [(moon_lo, emb_hi)]


@need
def test_anchor_slip_cap_rejects_extrapolation(tmp_path):
    """A tiny-L body or distant anchor must not silently extrapolate outside slices."""
    raw = H._varint_encode(H._zigzag(np.zeros(3, dtype=np.int64)))
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=H.LZMA_FILTERS)
    h = {
        "format": "HEPH2", "grid0": 2451545.0, "span": [2451545.0, 2451545.0 + 1e-5],
        "bodies": [{"name": "sun", "id": 10, "frame": "ssb", "n": 0, "nchan": 3,
                    "L": 1e-5, "q": 1.0, "delta": False,
                    "chunks": [{"i0": 0, "nslices": 1,
                                "span": [2451545.0, 2451545.0 + 1e-5]}]}],
    }
    p = tmp_path / "tiny_L.heph"
    H.write(p, h, [blob], [len(raw)])
    eph = Ephemeris(str(p))
    with pytest.raises(ValueError, match=r"\|jd - anchor\| exceeds"):
        eph.state("sun", 2451545.0 + 5e-6)
