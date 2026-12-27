"""Portable CCWIKI1: bounded JSON header plus a sequence of gzip members."""

import argparse
import gzip
import json
import struct
import tempfile
from pathlib import Path
from shutil import copyfileobj

from index import compact
from prepare_math import validate


def pack(root, output):
    m = json.loads((root / "manifest.json").read_bytes())
    validate(root, m)
    with tempfile.TemporaryFile(dir=output.parent) as tmp:
        for record in m["shards"]:
            start = tmp.tell()
            raw = (root / record["file"]).read_bytes()
            tmp.write(gzip.compress(raw, compresslevel=5, mtime=0))
            record.update(offset=start, compressed=tmp.tell() - start, bytes=len(raw))
        header = compact(m).encode()
        if len(header) > 48 * 1024**2:
            raise ValueError("Manifest too large")
        tmp.seek(0)
        with output.open("xb") as out:
            out.write(b"CCWIKI1\n" + struct.pack("<I", len(header)) + header)
            copyfileobj(tmp, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    pack(args.directory, args.output)
