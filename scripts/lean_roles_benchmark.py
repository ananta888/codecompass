"""Replay the Lean hard set on an exclusive five-slot server."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_ncm import plans
from codecompass_slice.lean_role_config import read_role_config
from codecompass_slice.lean_roles import role_config, run_roles
from scripts.lean_recursive_benchmark import SliceQueryService, collect


def replay(rows, server, output, *, config=None, prepared=None, workers=3):
    settings = role_config(config)
    if prepared is None:
        modes = {v["ncm"] for v in settings.values()} - {"off", "native"}
        prepared = {mode: plans([r["reply"] for r in rows], mode) for mode in sorted(modes)}
    if any(len(p) != len(rows) for p in prepared.values()):
        raise ValueError("Incomplete NCM plan")

    def generate(pair):
        index, row = pair
        record = {k: row[k] for k in ("i", "key", "q", "ids", "manifest", "revision")}
        return record | run_roles(
            row["reply"], server, config=settings, prepared={m: p[index] for m, p in prepared.items()}
        )

    with Path(output).open("x", encoding="utf-8") as out, ThreadPoolExecutor(workers) as pool:
        for record in pool.map(generate, enumerate(rows)):
            print(json.dumps(record, ensure_ascii=False), file=out, flush=True)
            print(record["key"], record["status"], record["tokens_evaluated"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "index", "server", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--role-config")
    parser.add_argument("--workers", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    replay(
        list(collect(SliceQueryService(repo_root=args.repo, index_path=args.index))),
        args.server,
        args.output,
        config=read_role_config(args.role_config) if args.role_config else None,
        workers=args.workers,
    )
