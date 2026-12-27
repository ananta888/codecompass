"""Offline corpus preparation and read-only search comparison for the public Lean benchmark."""

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codecompass_slice.xerj import Catalog, Provider

ROOT = Path(__file__).resolve().parents[1]
REVISION = "72fead102f663d5c7a407964a13dc0cf9d977207"
MANIFEST = "df29f1a6f8f7f5276dcd931720b539b57e6fcfd4e890c58d6021189efcbb0f1c"


def compare(provider, cases):
    rows = []
    for item in cases:
        target = item["ids"][0]
        if (item["revision"], item["manifest"]) != provider.catalog.scope[1:]:
            raise ValueError("case from different scope")
        name = provider.catalog.base.rows[target]["symbol"]
        if name not in item["q"]:
            raise ValueError("missing target name")
        for kind, q in [("named", item["q"]), ("masked", item["q"].replace(name, ""))]:
            start = time.monotonic()
            result = provider.lookup(q, scope=provider.catalog.scope, limit=50)
            ms = round((time.monotonic() - start) * 1000, 3)
            row = dict(case=item["i"], kind=kind, status=result["status"], combined_ms=ms)
            for k in ("local", "provider", "selected"):
                row[k] = result[k].index(target) + 1 if target in result[k] else None
            rows.append(row)
    report = dict(
        schema="codecompass.xerj_trial.v1",
        index=provider.catalog.index,
        symbols=len(provider.catalog.sources),
        scope=provider.catalog.scope,
        mode=provider.mode,
        rows=rows,
    )
    for kind in ("named", "masked"):
        subset = [r for r in rows if r["kind"] == kind]
        complete = all(r["status"] in {"ok", "empty"} for r in subset)
        stats = dict(total=len(subset), complete=complete)
        for k in ("local", "provider", "selected"):
            ranks = [r[k] for r in subset]
            stats[k] = (
                dict(
                    hits={str(n): sum(rank is not None and rank <= n for rank in ranks) for n in (1, 5, 10, 50)},
                    mrr50=round(statistics.mean(1 / rank if rank else 0 for rank in ranks), 4),
                )
                if k == "local" or complete
                else None
            )
        report[kind] = stats
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    sub = parser.add_subparsers(dest="operation", required=True)
    export = sub.add_parser("export")
    export.add_argument("file", type=Path)
    run = sub.add_parser("trial")
    run.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    payload = json.loads(args.index.read_bytes())
    if payload["state"]["manifest_hash"] != MANIFEST:
        parser.error("only the benchmark snapshot is supported")
    catalog = Catalog(payload, "lsernau/grh-lean", REVISION)
    if catalog.index != "cc-lean-848513ded2ab9b1cd650f23ee43deb5365227a862f8ac6c5d59a061c0d09ae13":
        parser.error("unrecognized catalog")
    if args.operation == "export":
        with args.file.open("x", encoding="utf-8") as f:
            for line in catalog.bulk():
                print(line, file=f)
        print(catalog.index)
        return
    cases = json.loads((ROOT / "docs/lean-dory-answers.json").read_bytes())["cases"]
    provider = Provider(catalog, mode="pilot", key=os.environ["CC_XERJ_READER_KEY"], port=args.port)
    report = compare(provider, cases)
    print(json.dumps(report, indent=2))
    if not all(report[k]["complete"] for k in ("named", "masked")):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
