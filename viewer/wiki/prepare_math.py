"""Two-pass, bounded-space dewiki -> CodeCompass. See README for deployment."""

import argparse
import concurrent.futures as cf
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

from index import build, compact, discover, export, initialize
from provision import activate, catalog
from stream_dump import extract


def plan(root, files, depth, exclude, roots=("Mathematik",)):
    paths = []
    for name, (_, digest) in files.items():
        path = root / (name + ".jsonl.gz")
        stamp = json.loads((root / (name + ".verified.json")).read_text())
        with path.open("rb") as src:
            if stamp["input"] != digest or stamp["output"] != hashlib.file_digest(src, "sha256").hexdigest():
                raise ValueError("Unverified discovery segment: " + name)
        paths.append(path)
    db = sqlite3.connect(":memory:")
    try:
        initialize(db)
        selected = discover(db, paths, roots, exclude, depth)
        levels = dict(db.execute("SELECT category, depth FROM selected ORDER BY depth, category"))
    finally:
        db.close()
    return paths, selected, levels


def run(args):
    date, folder, files = catalog(args.snapshot)
    work = args.work / date
    discovery = work / "discovery"
    discovery.mkdir(parents=True, exist_ok=True)
    jobs = [(folder + n, size, digest, discovery, None) for n, (size, digest) in files.items()]
    with cf.ProcessPoolExecutor(args.workers) as pool:
        for record in pool.map(extract, jobs):
            print("Discovery", record, flush=True)
    roots = ["Mathematik", *args.include]
    paths, selected, levels = plan(discovery, files, args.depth, args.exclude, roots)
    print("Categories by depth", sorted(Counter(levels.values()).items()), flush=True)
    if len(selected) < 2:
        raise ValueError("Missing category hierarchy")
    key = hashlib.sha256(compact(sorted(selected)).encode()).hexdigest()[:20]
    target = work / ("articles-" + key)
    target.mkdir(exist_ok=True)
    (target / "categories.json").write_text(compact(levels), encoding="utf8")
    if args.plan:
        return
    articles = paths
    if not args.preview:
        jobs = [(folder + n, size, digest, target, selected) for n, (size, digest) in files.items()]
        with cf.ProcessPoolExecutor(args.workers) as pool:
            for record in pool.map(extract, jobs):
                print("Selected", record, flush=True)
        articles = [target / (n + ".jsonl.gz") for n in files]
    out = args.output
    if out.exists():
        raise FileExistsError(out)
    dbfile = out.with_suffix(".sqlite")
    if dbfile.exists():
        raise FileExistsError(dbfile)
    out.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(dbfile)
    try:
        stats = build(db, articles, roots=roots, depth=args.depth, exclude=args.exclude, discovery_paths=paths)
        if not stats["edges"] or stats["count"] < 100:
            raise ValueError("Unexpected corpus size")
        manifest = export(db, out, stats, 40, date)
    finally:
        db.close()
    manifest.update(
        source=folder + "SHA256SUMS",
        depth=args.depth,
        excluded=args.exclude,
        mode="candidate-preview" if args.preview else "category-scan",
        root="Mathematik",
        roots=roots,
    )
    (out / "manifest.json").write_text(compact(manifest), encoding="utf8")
    (out / "categories.json").write_text(compact(levels), encoding="utf8")
    (out / "source.json").write_text(compact({"source": folder, "files": files}), encoding="utf8")
    validate(out, manifest)
    if args.publish:
        if args.preview or args.publish.absolute().parent != out.absolute().parent:
            raise ValueError("Only a complete adjacent release may be activated")
        activate(out, args.publish)
    print(compact(stats), flush=True)


def validate(out, manifest):
    seen = set()
    for i, part in enumerate(manifest["shards"]):
        raw = (out / part["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != part["sha256"]:
            raise ValueError("Bad shard checksum")
        articles = json.loads(raw)["articles"]
        if len(articles) != part["count"]:
            raise ValueError("Shard counts differ")
        for article in articles:
            title = article["title"]
            if title in seen or manifest["titles"].get(title) != i or not article["sections"]:
                raise ValueError("Title not matched")
            seen.add(title)
    if len(seen) != manifest["count"] or len(seen) != len(manifest["titles"]):
        raise ValueError("Incomplete pack")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--snapshot")
    p.add_argument("--publish", type=Path)
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    p.add_argument("--depth", type=int, default=10)
    p.add_argument("--include", action="append", default=[], help="Additional root category")
    p.add_argument("--exclude", action="append", default=[])
    p.add_argument("--plan", action="store_true", help="Only scan category hierarchy and list sizes")
    p.add_argument("--preview", action="store_true", help="Only first-pass formula and topic candidates")
    args = p.parse_args()
    if args.depth < 1 or (args.publish and (args.preview or args.plan)):
        p.error("Invalid depth or incomplete publication")
    run(args)
