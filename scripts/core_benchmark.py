"""Measure the repository search on one immutable source tree, before and after changes."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports"
CORPUS = REPORT / "core-corpus.zip"
QUERIES = REPORT / "core-questions.tsv"
TREE = "3c5fb93bfb7d096598eaea4966af985f57f118bd"
CORPUS_SHA = "191e292532b81b52fe35355f42d3f94d2b9a3bfd2a8fc23ea6de8053becc2559"
QUESTION_SHA = "9d37e62f58d1857be0b2c168f9dcc218ce6cfc4948e0bb651d11644e0ae7c215"
K = 5


def check(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Changed fixture {path.name}")


def questions():
    check(QUERIES, QUESTION_SHA)
    with QUERIES.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def measure(paths, expected):
    if expected == "-":
        return {"empty": int(not paths)}
    wanted = set(expected.split("|"))
    first = next((i for i, p in enumerate(paths, 1) if p in wanted), 0)
    found = len(wanted.intersection(paths))
    return dict(top1=int(first == 1), hit=int(bool(found)), recall=found / len(wanted),
                complete=int(found == len(wanted)), rr=1 / first if first else 0)


def summary(rows):
    out = {"questions": len(rows)}
    for field in ("top1", "hit", "recall", "complete", "rr", "empty"):
        values = [row[field] for row in rows if field in row]
        if values:
            out[field] = round(mean(values), 5)
    return out


def evaluate(repo, implementation):
    # This function is called only by an isolated interpreter to prevent shared module caches.
    sys.path.insert(0, str(implementation))
    from codecompass_slice.indexer import RepositoryIndexer
    from codecompass_slice.query_service import SliceQueryService
    index_path = repo.parent / "artifact.json"
    indexed = RepositoryIndexer(repo_root=repo, index_path=index_path).index()
    service = SliceQueryService(repo_root=repo, index_path=index_path)
    rows = []
    for q in questions():
        if q["paths"] != "-" and not all((repo / f).is_file() for f in q["paths"].split("|")):
            raise ValueError("Unknown gold path " + q["id"])
        reply = service.query(q["query"], limit=K)
        paths = [result["path"] for result in reply["results"]]
        if len(set(paths)) != len(paths) or len(paths) > K:
            raise ValueError("Duplicate or excess hits")
        rows.append(dict(id=q["id"], paths=paths, **measure(paths, q["paths"])))
    stats = {prefix: summary([r for r in rows if r["id"][0] in prefix])
             for prefix in ("S", "F", "Q", "SFQ", "A", "N")}
    digest = hashlib.sha256()
    for module in sorted(sys.modules):
        if module.split(".")[0] in ("codecompass_slice", "ananta_codecompass", "ananta_contracts"):
            path = getattr(sys.modules[module], "__file__", None)
            if path:
                p = Path(path).resolve()
                digest.update(p.relative_to(implementation).as_posix().encode())
                digest.update(p.read_bytes())
    return dict(tree=TREE, source_sha256=CORPUS_SHA, questions_sha256=QUESTION_SHA,
                implementation_sha256=digest.hexdigest(), manifest=indexed.manifest_hash,
                files=indexed.summary["file_count"], k=K, stats=stats, rows=rows)


def run(baseline):
    check(CORPUS, CORPUS_SHA)
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp).resolve() / "corpus"
        with zipfile.ZipFile(CORPUS) as archive:
            archive.extractall(repo)
        implementation = repo if baseline else ROOT
        raw = subprocess.check_output([sys.executable, "-IB", str(Path(__file__).resolve()),
                                       "--worker", str(repo), str(implementation)], cwd=tmp, timeout=180)
        return json.loads(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true", help="Run the archived implementation")
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(evaluate(*map(Path, args.worker))))
        return
    result = run(args.baseline)
    name = "core-baseline.json" if args.baseline else "core-current.json"
    (REPORT / name).write_text(json.dumps(result, indent=2) + "\n")
    print(name, result["files"], result["stats"])


if __name__ == "__main__":
    main()
