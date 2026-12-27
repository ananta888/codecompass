"""Install a previously generated CodeCompass math archive, without downloading dewiki again."""

import argparse
import gzip
import hashlib
import io
import json
import struct
import tempfile
from pathlib import Path

from index import compact
from prepare_math import validate
from provision import activate

LIMIT = 48 * 1024**2


def install(source, folder, digest, publish=None):
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(folder)
    if publish and (
        folder.absolute().parent != publish.absolute().parent
        or folder.absolute() == publish.absolute()
        or (publish.exists() and not publish.is_symlink())
    ):
        raise ValueError("Publish must be a separate adjacent symlink")
    folder.parent.mkdir(exist_ok=True, parents=True)
    with source.open("rb") as f, tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest.lower():
            raise ValueError("Check SHA256 of archive")
        f.seek(0)
        if f.read(8) != b"CCWIKI1\n":
            raise ValueError("Unknown format")
        size = struct.unpack("<I", f.read(4))[0]
        if size > LIMIT:
            raise ValueError("Index too large")
        m = json.loads(f.read(size))
        if m["version"] != 1 or not m["shards"] or (publish and m.get("mode") != "category-scan"):
            raise ValueError("Require a full export for publication")
        stage = Path(tmp) / "verified"
        stage.mkdir()
        start = f.tell()
        for i, s in enumerate(m["shards"]):
            if (
                s["file"] != f"part-{i:05}.json"
                or s["offset"] != f.tell() - start
                or not (0 < s["compressed"] <= LIMIT and 0 < s["bytes"] <= LIMIT)
            ):
                raise ValueError("Invalid archive entry")
            with gzip.GzipFile(fileobj=io.BytesIO(f.read(s["compressed"]))) as data:
                raw = data.read(s["bytes"] + 1)
            if len(raw) != s["bytes"] or hashlib.sha256(raw).hexdigest() != s["sha256"]:
                raise ValueError("Incorrect archive payload")
            (stage / s["file"]).write_bytes(raw)
        if f.read(1):
            raise ValueError("Unexpected trailing data")
        validate(stage, m)
        (stage / "manifest.json").write_text(compact(m), encoding="utf-8")
        stage.rename(folder)
    if publish:
        activate(folder, publish)
    return m["count"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--sha256", required=True)
    p.add_argument("--publish", type=Path)
    a = p.parse_args()
    print(install(a.archive, a.folder, a.sha256, a.publish), "articles verified")
