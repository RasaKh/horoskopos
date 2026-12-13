"""Convert pre-rename .oae files (OAE1) to .heph (HEPH2) in place: the magic,
the header's "format" field, per-body "chunks" wrapper and CRC-32/raw_len are
updated; data is untouched.

usage: python convert_oae.py FOLDER_OR_FILES...
"""
import glob
import json
import os
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from horoskopos_core import _heph  # noqa: E402

if len(sys.argv) < 2:
    sys.exit("usage: convert_oae.py FOLDER_OR_FILES...")

paths = []
for a in sys.argv[1:]:
    paths += sorted(glob.glob(os.path.join(a, "*.oae"))) if os.path.isdir(a) else [a]

for p in paths:
    if not p.endswith(".oae"):
        print("skip (does not end with .oae):", p)
        continue
    with open(p, "rb") as f:
        d = f.read()
    if len(d) < 8 or d[:4] != b"OAE1":
        print("skip (not OAE1):", p)
        continue
    (hl,) = struct.unpack("<I", d[4:8])
    if hl == 0 or 8 + hl > len(d):
        raise ValueError(f"{p}: truncated header")
    h = json.loads(d[8:8 + hl])
    h["format"] = _heph.FORMAT
    data = d[8 + hl:]
    for b in h["bodies"]:
        off, nb = b.pop("offset"), b.pop("nbytes")
        i0, nslices = b.pop("i0"), b.pop("nslices")
        b.pop("crc32", None)
        b.pop("raw_len", None)
        if off < 0 or nb <= 0 or off + nb > len(data):
            raise ValueError(f"{p}: body {b['name']} extends past EOF")
        blob = data[off:off + nb]
        count = nslices * b["nchan"] * (b["n"] + 1)
        raw = _heph._decompress(blob, 10 * count)
        b["chunks"] = [{
            "i0": i0,
            "nslices": nslices,
            "offset": off,
            "nbytes": nb,
            "span": b.get("span", h["span"]),
            "crc32": zlib.crc32(blob) & 0xFFFFFFFF,
            "raw_len": len(raw),
        }]
    _heph.validate_header(h, len(data))
    nh = json.dumps(h, separators=(",", ":"), allow_nan=False).encode()
    out = p[:-4] + ".heph"
    tmp = out + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(b"HEPH" + struct.pack("<I", len(nh)) + nh + data)
        os.replace(tmp, out)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    os.remove(p)
    print(os.path.basename(p), "->", os.path.basename(out))
