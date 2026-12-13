"""Rewrite .heph files as uniform HEPH2: every body uses `"chunks": [...]`,
with bodies whose decoded size exceeds build_ephem.CHUNK_BYTES split into
multiple independently decodable chunks of whole slices. Lossless: every
coefficient integer is checked to be identical after the rewrite, and the
header's other fields (accuracy records, spans, frames) are carried over
unchanged.

usage: python rechunk.py OUTDIR FILE_OR_DIR...
"""
from __future__ import annotations

import copy
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
from build_ephem import encode_segments  # noqa: E402
from horoskopos_core import _heph as H  # noqa: E402


def segments(header, data):
    """Yield (body, ints) with ints the full (nslices, nchan, n+1) array."""
    for b in header["bodies"]:
        segs = b["chunks"]
        parts = [H.decode_body(data[s["offset"]:s["offset"] + s["nbytes"]], s["nslices"], b["n"],
                               b["delta"], b["nchan"], s.get("crc32"), s.get("raw_len")) for s in segs]
        yield b, segs, np.concatenate(parts)


def rewrite(src, dst):
    with open(src, "rb") as f:
        header, off = H.read_header(f)
        data = f.read()
    H.validate_header(header, len(data))
    new = copy.deepcopy(header)
    new["bodies"], blobs, raw_lens, checks = [], [], [], []
    for b, segs, ints in segments(header, data):
        nb = {k: v for k, v in b.items() if k not in ("i0", "nslices", "offset", "nbytes", "crc32", "raw_len", "chunks")}
        i0 = segs[0]["i0"]
        g0 = header["grid0"]
        lo, hi = nb.get("span", header["span"])      # coverage the reader will use
        lo, hi = max(lo, g0 + i0 * nb["L"]), min(hi, g0 + (i0 + len(ints)) * nb["L"])
        delta, chunks, bl, rls = encode_segments(ints, i0, nb["L"], (lo, hi))
        if not chunks:
            raise RuntimeError(f"{src}: {b['name']}: expected non-empty chunks")
        nb["delta"] = delta
        nb["chunks"] = chunks
        new["bodies"].append(nb)
        blobs += bl
        raw_lens += rls
        checks.append((b["name"], ints, i0, chunks, bl, delta, nb))
    H.write(dst, new, blobs, raw_lens)
    # independent re-read of the written file: format, chunks, and coefficients must match
    with open(dst, "rb") as f:
        h2, off2 = H.read_header(f)
        d2 = f.read()
    H.validate_header(h2, len(d2))
    if h2["format"] != "HEPH2":
        raise RuntimeError(f"{dst}: expected format HEPH2, got {h2['format']!r}")
    for (name, ints, _, _, _, _, _), (b, _, ints2) in zip(checks, segments(h2, d2), strict=True):
        if "chunks" not in b or not b["chunks"]:
            raise RuntimeError(f"{dst}: {name}: missing chunks")
        if any(fk in b for fk in H._FLAT_SEG_KEYS):
            raise RuntimeError(f"{dst}: {name}: unexpected flat segment key")
        if not np.array_equal(ints, ints2):
            raise RuntimeError(f"{src}: {name}: coefficients changed")
    return os.path.getsize(src), os.path.getsize(dst), sum("chunks" in b for b in h2["bodies"])


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    files = []
    for a in sys.argv[2:]:
        files += sorted(glob.glob(os.path.join(a, "*.heph"))) if os.path.isdir(a) else [a]
    for p in files:
        a, b, nch = rewrite(p, os.path.join(out, os.path.basename(p)))
        print(f"{os.path.basename(p):38s} {a/1e6:8.3f} -> {b/1e6:8.3f} MB  chunked bodies: {nch}", flush=True)
