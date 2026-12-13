"""Add per-chunk crc32/raw_len to existing HEPH2 headers (data unchanged)."""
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
    sys.exit("usage: add_checks.py FOLDER_OR_FILES...")

paths = []
for a in sys.argv[1:]:
    paths += sorted(glob.glob(os.path.join(a, "*.heph"))) if os.path.isdir(a) else [a]

for p in paths:
    with open(p, "rb") as f:
        d = f.read()
    if len(d) < 8 or d[:4] != b"HEPH":
        raise ValueError(f"{p}: not a .heph file")
    (hl,) = struct.unpack("<I", d[4:8])
    if hl == 0 or 8 + hl > len(d):
        raise ValueError(f"{p}: truncated header")
    h = json.loads(d[8:8 + hl])
    data = d[8 + hl:]
    for b in h["bodies"]:
        for ch in b["chunks"]:
            off, nb = ch["offset"], ch["nbytes"]
            if off < 0 or nb <= 0 or off + nb > len(data):
                raise ValueError(f"{p}: body {b['name']} extends past EOF")
            blob = data[off:off + nb]
            count = ch["nslices"] * b["nchan"] * (b["n"] + 1)
            raw = _heph._decompress(blob, 10 * count)
            ch["crc32"] = zlib.crc32(blob) & 0xFFFFFFFF
            ch["raw_len"] = len(raw)
    _heph.validate_header(h, len(data))
    nh = json.dumps(h, separators=(",", ":"), allow_nan=False).encode()
    tmp = p + ".tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(b"HEPH" + struct.pack("<I", len(nh)) + nh + data)
        os.replace(tmp, p)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
print("done")
