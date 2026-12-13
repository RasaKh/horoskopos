"""Mutation fuzzing of both readers.

C (ASan+UBSan build of tests/fuzz_one.c): every mutant must load and answer
or fail with an error code; never crash, hang or trip a sanitizer.
Python: the same mutant must load and answer or raise one of the reader's
documented errors (FormatError, CorruptData, OutOfRange, KeyError,
ValueError); anything else (IndexError, OverflowError, ...) is a failure.
Parity: C and Python must agree on whether the mutant opens at all.

"deep" mutations corrupt the decoded payload and then re-sign it (valid
LZMA2, CRC-32 and raw_len), so the varint, delta, Clenshaw and element
code paths are reached instead of stopping at the CRC check."""
import json
import lzma
import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from horoskopos_core import Ephemeris, OutOfRange  # noqa: E402
from horoskopos_core._heph import (LZMA_FILTERS, CorruptData, FormatError, _varint_decode,  # noqa: E402
                                   _varint_encode, _zigzag, _unzigzag)

EXPECTED = (FormatError, CorruptData, OutOfRange, KeyError, ValueError)
WEIRD = [0, -1, 1, 2**31 - 1, 2**31, 2**63 - 1, -2**63, 2**64, 1e308, -1e308, 1e-308, 0.5, "x",
         None, True, [], {}, "1e5", "0x10", 1e305, 5e-324, 1e-310, 2.2250738585072014e-308]
RAW_NUMBERS = [b"1e-400", b"5e-324", b"1" + b"0" * 70, b"-0.0e-5", b"0." + b"0" * 60 + b"1",
               b"1e309", b"1E+2", b"-0", b"2.2250738585072014e-308", b"123456789012345678901234567890"]


def split(d):
    hl = struct.unpack("<I", d[4:8])[0]
    return json.loads(d[8:8 + hl]), d[8 + hl:]


def join(h, data, raw_header=None):
    hb = raw_header if raw_header is not None else json.dumps(h, separators=(",", ":")).encode()
    return b"HEPH" + struct.pack("<I", len(hb)) + hb + data


def segments(h):
    """Flat list of HEPH2 chunk dicts in blob order."""
    out = []
    for b in h["bodies"]:
        out.extend(b["chunks"] if isinstance(b.get("chunks"), list) else [])
    return out


def seg_of(b):
    """The chunk of body b that single-segment mutations act on."""
    return b["chunks"][0]


def resign(h, data, i, raw):
    """Replace segment i's payload by LZMA2(raw), fixing offsets, CRC, raw_len."""
    blob = lzma.compress(raw, format=lzma.FORMAT_RAW, filters=LZMA_FILTERS)
    segs = segments(h)
    parts = [data[b["offset"]:b["offset"] + b["nbytes"]] for b in segs]
    parts[i] = blob
    off = 0
    for b, p in zip(segs, parts):
        b["offset"], b["nbytes"] = off, len(p)
        off += len(p)
    segs[i]["crc32"] = zlib.crc32(blob) & 0xFFFFFFFF
    segs[i]["raw_len"] = len(raw)
    return join(h, b"".join(parts))


def raw_of(h, data, i):
    b = segments(h)[i]
    return lzma.decompress(data[b["offset"]:b["offset"] + b["nbytes"]], format=lzma.FORMAT_RAW,
                           filters=LZMA_FILTERS)


def mutate(rnd, d):
    kind = rnd.choice(["flip_header", "flip_data", "truncate", "field", "field_nocrc", "hdrlen",
                       "json_garbage", "dup_body", "extend", "near_limit",
                       "deep_bytes", "deep_values", "deep_trunc", "deep_overlong",
                       "raw_number", "inf_bounds", "long_key", "const_conflict", "chunks", "chunk_field"])
    h, data = split(d)
    bi = rnd.randrange(len(h["bodies"]))
    si = rnd.randrange(len(segments(h)))      # segment index (a body, or one HEPH2 chunk)
    if kind == "flip_header":
        hb = bytearray(json.dumps(h, separators=(",", ":")).encode())
        for _ in range(rnd.randint(1, 8)):
            hb[rnd.randrange(len(hb))] = rnd.randrange(256)
        return kind, join(None, data, bytes(hb))
    if kind == "flip_data":
        db = bytearray(data)
        for _ in range(rnd.randint(1, 20)):
            db[rnd.randrange(len(db))] = rnd.randrange(256)
        if rnd.random() < 0.5:
            for b in segments(h):
                b.pop("crc32", None)
        return kind, join(h, bytes(db))
    if kind == "truncate":
        return kind, d[:rnd.randrange(len(d))]
    if kind in ("field", "field_nocrc"):
        if kind == "field_nocrc":
            for b in segments(h):
                b.pop("crc32", None)
        if rnd.random() < 0.3:
            key = rnd.choice(["grid0", "span", "format", "bodies", "constants"])
            h[key] = rnd.choice(WEIRD + [[1, 0], [0, 1e300], "HEPH1", {"EMRAT": -1}])
        else:
            b = h["bodies"][bi]
            key = rnd.choice(["n", "nchan", "L", "q", "i0", "nslices", "delta", "offset", "nbytes",
                              "raw_len", "frame", "name", "scale", "mu", "nmot", "id", "span",
                              "precise_span"])
            b[key] = rnd.choice(WEIRD + ["elem", "geo", "helio", "ssb", "earth", "a\\u0041",
                                         "a" * 40, [1, 2, 3, 4, 5, 6], [0, 1e12]])
        return kind, join(h, data)
    if kind == "hdrlen":
        d = bytearray(d)
        d[4:8] = struct.pack("<I", rnd.choice([0, 1, 7, len(d), len(d) - 8, 2**31, 2**32 - 1,
                                               rnd.randrange(2**32)]))
        return kind, bytes(d)
    if kind == "json_garbage":
        g = rnd.choice([b"{", b"[" * 30, b'{"bodies":[{}]}', b'"' * 50, b"{" * 100000,
                        b'{"format":"HEPH2","grid0":0,"span":[0,1],"bodies":[' + b"{}," * 5000 + b"{}]}",
                        b'{"format":"HEPH2","grid0":0x10,"span":[0,1],"bodies":[]}'])
        return kind, join(None, data, g)
    if kind == "dup_body":
        h["bodies"].append(dict(h["bodies"][0]))
        return kind, join(h, data)
    if kind == "extend":
        return kind, d + os.urandom(rnd.randint(1, 5000))
    if kind == "raw_number":   # number literals json.dumps would never write
        hb = json.dumps(h, separators=(",", ":")).encode()
        key = rnd.choice([b'"L":', b'"q":', b'"grid0":', b'"AU":', b'"tol_km":', b'"nmot":'])
        at = hb.find(key)
        if at >= 0:
            st = at + len(key)
            en = st
            while en < len(hb) and hb[en:en + 1] not in (b",", b"}", b"]"):
                en += 1
            hb = hb[:st] + rnd.choice(RAW_NUMBERS) + hb[en:]
        return kind, join(None, data, hb)
    if kind == "inf_bounds":   # slice bounds overflow to +-inf
        b = h["bodies"][bi]
        b.update(L=rnd.choice([1e305, 1e300, 1.7e308]))
        seg_of(b).update(i0=-10000, nslices=20000)
        b.pop("span", None)
        return kind, join(h, data)
    if kind == "long_key":
        h["k" * rnd.choice([255, 256, 257, 1000])] = 1
        return kind, join(h, data)
    if kind == "const_conflict":
        h.setdefault("constants", {})["AU"] = rnd.choice([149597870.7, 149597870.0, 1.0])
        if rnd.random() < 0.3:
            h["constants"]["X" * rnd.choice([15, 16])] = 1.0
        return kind, join(h, data)
    if kind == "near_limit":   # legal-looking sizes that would decode to GBs
        b = h["bodies"][bi]
        sg = seg_of(b)
        sg["nslices"] = rnd.choice([10**6, 10**7, 10**8, 10**9])
        b["n"] = rnd.choice([b["n"], 255])
        b["span"] = h["span"] = [h["grid0"] + sg["i0"] * b["L"], h["grid0"] + (sg["i0"] + 1) * b["L"]]
        sg["span"] = list(b["span"])
        b["chunks"] = [sg]
        if rnd.random() < 0.5:
            sg.pop("raw_len", None)
        h["bodies"] = [b]      # isolate b so other bodies' spans don't mask MAX_BODY_BYTES
        return kind, join(h, data)
    if kind == "chunks":       # HEPH2 chunk-list structure attacks
        cb = [b for b in h["bodies"] if isinstance(b.get("chunks"), list) and len(b["chunks"]) > 1]
        b = rnd.choice(cb) if cb else h["bodies"][bi]
        what = rnd.choice(["swap", "dup", "overlap", "empty", "as_heph1", "flat_too", "drop_chunks",
                           "many", "gap_span", "outside", "nonlist", "scalar_chunk", "drop_first",
                           "huge_count"])
        ch = b.get("chunks")
        if what == "as_heph1":
            h["format"] = "HEPH1"
        elif what == "flat_too":
            b.update(i0=0, nslices=1, offset=0, nbytes=1)
        elif what == "drop_chunks":
            b.pop("chunks", None)
        elif what == "nonlist":
            b["chunks"] = rnd.choice([{}, "x", 5, None, {"i0": 0}])
        elif what == "empty":
            b["chunks"] = []
        elif what == "many":
            b["chunks"] = [dict(ch[0]) if ch else {} for _ in range(rnd.choice([4097, 20000]))]
        elif what == "huge_count":
            b["chunks"] = [dict(c) for c in (ch or [{}])] * rnd.choice([2, 50, 5000])
        elif ch and len(ch) > 1:
            if what == "swap":
                ch[0], ch[1] = ch[1], ch[0]
            elif what == "dup":
                ch.append(dict(ch[0]))
            elif what == "overlap":
                ch[1]["span"] = [ch[0]["span"][0], ch[1]["span"][1]]
            elif what == "gap_span":
                ch[1]["span"] = [ch[1]["span"][0] + rnd.choice([1.0, 1e6]), ch[1]["span"][1]]
            elif what == "outside":
                ch[-1]["span"] = [ch[-1]["span"][0], ch[-1]["span"][1] + rnd.choice([1.0, 1e6, 1e300])]
            elif what == "scalar_chunk":
                ch[0] = rnd.choice([1, "x", None, [], 1.5])
            elif what == "drop_first":
                ch.pop(0)
        return kind, join(h, data)
    if kind == "chunk_field":  # corrupt one field of one chunk (or body)
        sg = segments(h)[si]
        key = rnd.choice(["i0", "nslices", "offset", "nbytes", "crc32", "raw_len", "span"])
        sg[key] = rnd.choice(WEIRD + [[1, 0], [0, 1e300], [sg.get("span", [0, 1])[0], sg.get("span", [0, 1])[0]]])
        return kind, join(h, data)
    # deep mutations: valid LZMA2 + CRC + raw_len around a corrupted payload
    raw = bytearray(raw_of(h, data, si))
    if kind == "deep_bytes":
        for _ in range(rnd.randint(1, 30)):
            raw[rnd.randrange(len(raw))] = rnd.randrange(256)
    elif kind == "deep_trunc":
        raw = raw[:rnd.randrange(len(raw))] if rnd.random() < 0.5 else raw + os.urandom(rnd.randint(1, 50))
    elif kind == "deep_overlong":
        pos = rnd.randrange(len(raw))
        raw[pos:pos] = rnd.choice([b"\x80" * 10 + b"\x01", b"\xff" * 9 + b"\x7f", b"\xff" * 9 + b"\x01",
                                   b"\x80" * 12])
    else:  # deep_values: valid varints, absurd numbers (huge, delta overflow, e >= 1, NaN-ish)
        sg = segments(h)[si]
        body = next(x for x in h["bodies"] if sg is x or sg in x.get("chunks", ()))
        count = sg["nslices"] * body["nchan"] * (body["n"] + 1)
        vals = _unzigzag(_varint_decode(bytes(raw), count)).copy()
        for _ in range(rnd.randint(1, 20)):
            vals[rnd.randrange(count)] = rnd.choice([2**62, -2**62, 2**63 - 1, -2**63, 10**15, -10**15])
        raw = bytearray(_varint_encode(_zigzag(vals)))
    return kind, resign(h, data, si, bytes(raw))


def python_check(*paths):
    """Returns (opened, error-or-None)."""
    try:
        eph = Ephemeris(*paths)
    except EXPECTED:
        return False, None
    except Exception as e:  # noqa: BLE001
        return False, f"open raised {type(e).__name__}: {e}"
    for body in eph.bodies:
        cov = eph.coverage(body)
        for lo, hi in cov[:2]:
            for f in (0.0, 0.5, 1.0):
                jd = lo * (1 - f) + hi * f
                for center in ("ssb", "sun", "earth"):
                    try:
                        eph.state(body, jd, center=center)
                    except EXPECTED:
                        pass
                    except Exception as e:  # noqa: BLE001
                        return True, f"query raised {type(e).__name__}: {e}"
    return True, None


def main(exe, n_cases, seeds, seed=1):
    rnd = random.Random(seed)
    seed_data = []
    for s in seeds:
        with open(s, "rb") as f:
            seed_data.append(f.read())
    stats, bad, mism = {}, 0, 0
    done = 0
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "m.heph")
        for i in range(n_cases):
            si = rnd.randrange(len(seeds))
            kind, mutant = mutate(rnd, seed_data[si])
            with open(p, "wb") as f:
                f.write(mutant)
            companions = [s for j, s in enumerate(seeds) if j != si]
            stats[kind] = stats.get(kind, 0) + 1
            done += 1
            try:
                r = subprocess.run([exe, p] + companions, capture_output=True, text=True, timeout=120)
            except subprocess.TimeoutExpired:
                bad += 1
                print("TIMEOUT", kind)
                continue
            failed = r.returncode != 0 or "Sanitizer" in r.stderr or "runtime error" in r.stderr
            lines = r.stdout.strip().splitlines()
            c_open_alone = lines[:1] == ["0"]
            c_open_all = lines[1:2] == ["0"]
            py_open_alone, py_err1 = python_check(p)
            py_open_all, py_err2 = python_check(p, *companions)
            py_err = py_err1 or py_err2
            if failed or py_err:
                bad += 1
                keep = os.path.join(os.path.dirname(os.path.abspath(exe)), f"crash_{seed}_{i}.heph")
                with open(keep, "wb") as f:
                    f.write(mutant)
                print("FAIL", kind, "C rc", r.returncode, py_err or "", keep, r.stderr[:600])
                if bad > 5:
                    break
            elif c_open_alone != py_open_alone or c_open_all != py_open_all:
                mism += 1
                print(f"PARITY {kind}: alone C={c_open_alone}/Py={py_open_alone}, "
                      f"with_companions C={c_open_all}/Py={py_open_all}")
    print(f"{done} mutants ({', '.join(f'{k}:{v}' for k, v in sorted(stats.items()))}) -> "
          f"{bad} failures, {mism} C/Python parity mismatches")
    return 1 if bad or mism else 0


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit("usage: fuzz.py FUZZ_ONE N SEED.heph [SEED.heph...]")
    sys.exit(main(sys.argv[1], int(sys.argv[2]), sys.argv[3:]))
