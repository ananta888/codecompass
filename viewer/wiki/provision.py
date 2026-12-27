"""Plan or publish a complete dewiki current-export category traversal on POSIX."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from index import build, compact, export

BASE = "https://dumps.wikimedia.org/other/mediawiki_content_current/dewiki/"
DATE = r"\d{4}-\d{2}-\d{2}"
MIB = 1024**2


def request(url):
    return urlopen(
        Request(url, headers={"User-Agent": "CodeCompass/1.0 (https://github.com/ananta888/codecompass)"}), timeout=120
    )


def metadata(url):
    with request(url) as stream:
        raw = stream.read(2 * MIB + 1)
        if len(raw) > 2 * MIB:
            raise ValueError("Unexpected directory response")
        return raw.decode()


def catalog(snapshot=None):
    if not snapshot:
        snapshot = max(re.findall(rf'href="({DATE})/"', metadata(BASE)))
    if not re.fullmatch(DATE, snapshot):
        raise ValueError("Invalid snapshot")
    folder = BASE + snapshot + "/xml/bzip2/"
    listing = metadata(folder)
    pattern = rf"dewiki-{snapshot}-p[0-9]+p[0-9]+\.xml\.bz2"
    sizes = {name: int(size) for name, size in re.findall(rf'href="({pattern})".*?</a>.*?(\d+)\s*$', listing, re.M)}
    files = {}
    for line in metadata(folder + "SHA256SUMS").splitlines():
        if not line.strip():
            continue
        row = re.fullmatch(rf"([0-9a-f]{{64}})\s+\*?({pattern})", line)
        if not row or row[2] in files:
            raise ValueError("Malformed SHA256SUMS")
        files[row[2]] = row[1]
    if not files or files.keys() != sizes.keys() or min(sizes.values()) <= 0:
        raise ValueError("Incomplete export or file sizes")
    return snapshot, folder, {k: (sizes[k], v) for k, v in files.items()}


class VerifiedFiles:
    def __init__(self, folder, files, cache, low_disk):
        self.folder, self.files, self.cache, self.low_disk = folder, files, cache, low_disk

    def __iter__(self):
        self.cache.mkdir(parents=True, exist_ok=True)
        for name, (size, digest) in self.files.items():
            dest = self.cache / name
            if dest.exists():
                with dest.open("rb") as src:
                    if dest.stat().st_size != size or hashlib.file_digest(src, "sha256").hexdigest() != digest:
                        raise ValueError(f"Cached file mismatch: {dest}")
            else:
                h = hashlib.sha256()
                with request(self.folder + name) as src, tempfile.NamedTemporaryFile(dir=self.cache) as out:
                    while chunk := src.read(MIB):
                        if out.tell() + len(chunk) > size:
                            raise ValueError("Oversized download")
                        h.update(chunk)
                        out.write(chunk)
                    if out.tell() != size or h.hexdigest() != digest:
                        raise ValueError(f"Download mismatch: {name}")
                    out.flush()
                    # Link only a complete file. Never replace a previously cached export.
                    os.link(out.name, dest)
            yield dest
            if self.low_disk:
                dest.unlink()


def preflight(work, publish, files, low_disk):
    # Allow for staging, SQLite, journal, and graph size. Estimates are not upper bounds.
    sizes = [v[0] for v in files.values()]
    compressed = max(sizes) if low_disk else sum(sizes)
    required = {}
    for root, needed in [(work, compressed + 8192 * MIB), (publish.parent, 4096 * MIB)]:
        while not root.exists():
            root = root.parent
        dev = root.stat().st_dev
        free = shutil.disk_usage(root).free
        used = required.get(dev, {}).get("required", 0)
        required[dev] = dict(path=str(root), available=free, required=needed + used)
    return list(required.values())


def activate(folder, publish):
    if not (folder / "manifest.json").is_file():
        raise ValueError("Missing manifest")
    tmp = publish.parent / (".next-" + uuid.uuid4().hex)
    tmp.symlink_to(folder.name, target_is_directory=True)
    try:
        os.replace(tmp, publish)
    finally:
        tmp.unlink(missing_ok=True)


def provision(args):
    snapshot, url, files = catalog(args.snapshot)
    work = args.work.absolute()
    publish = args.publish.absolute()
    if not publish.name or (publish.exists() and not publish.is_symlink()):
        raise ValueError("--publish must name a new path or symlink")
    space = preflight(work, publish, files, args.low_disk)
    print(
        compact(
            dict(
                snapshot=snapshot,
                compressed=sum(v[0] for v in files.values()),
                files=len(files),
                space=space,
                mode="apply" if args.apply else "plan",
            )
        ),
        flush=True,
    )
    if not args.apply:
        return
    if any(v["available"] < v["required"] for v in space):
        raise RuntimeError("Insufficient space; build off-host and transfer only the published pack")
    work.mkdir(parents=True, exist_ok=True)
    publish.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as stage:
        cache = Path(stage) / "segments" if args.low_disk else work / snapshot
        db = sqlite3.connect(Path(stage) / "graph.db")
        try:
            stats = build(db, VerifiedFiles(url, files, cache, args.low_disk), depth=args.depth, exclude=args.exclude)
            if stats["count"] < 100 or not stats["edges"]:
                raise ValueError("Implausible corpus; previous version retained")
            dest = publish.parent / (publish.name + "-" + snapshot + "-" + uuid.uuid4().hex[:12])
            manifest = export(db, dest, stats, 500, snapshot)
            manifest.update(source=url + "SHA256SUMS", depth=args.depth, excluded=args.exclude)
            (dest / "manifest.json").write_text(compact(manifest), encoding="utf-8")
            for part in manifest["shards"]:
                raw = (dest / part["file"]).read_bytes()
                if (
                    hashlib.sha256(raw).hexdigest() != part["sha256"]
                    or len(json.loads(raw)["articles"]) != part["count"]
                ):
                    raise ValueError("Invalid pack")
            activate(dest, publish)
            print(compact(dict(target=str(dest), **stats)))
        finally:
            db.close()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work", type=Path, required=True)
    cli.add_argument("--publish", type=Path, required=True)
    cli.add_argument("--snapshot", help="YYYY-MM-DD, defaults to newest listed export")
    cli.add_argument("--low-disk", action="store_true", help="Download twice, keep only one verified part at a time")
    cli.add_argument("--depth", type=int, default=10)
    cli.add_argument("--exclude", action="append", default=[])
    cli.add_argument("--apply", action="store_true", help="Without this flag, read public metadata only")
    provision(cli.parse_args())
