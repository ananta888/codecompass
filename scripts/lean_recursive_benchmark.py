"""Replay the Qwen experiment after verifying the selected source graph with Lean."""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_local import run_local
from codecompass_slice.query_service import SliceQueryService
from scripts.lean_chain_benchmark import prepare


def collect(service):
    for row in prepare(service):
        reply = service.query(row["q"], limit=5)
        if [x["id"] for x in reply["lean_context"]["cards"]] != row["ids"]:
            raise ValueError("Candidate drift")
        yield dict(
            row, reply={k: reply[k] for k in ("question", "manifest_hash", "lean_chain", "lean_context", "warnings")}
        )


def replay(rows, server, output, *, staged=False, ncm="native", prepared=None):
    from codecompass_slice.lean_ncm import plans

    if prepared is None:
        prepared = plans([row["reply"] for row in rows], ncm)
    if len(prepared) != len(rows):
        raise ValueError("Missing NCM plans")

    def generate(pair):
        row, plan = pair
        return {k: row[k] for k in ("i", "key", "q", "ids", "manifest", "revision", "settings")} | run_local(
            row["reply"], server, staged=staged, plan=plan
        )

    with Path(output).open("x", encoding="utf-8") as out, ThreadPoolExecutor(4) as pool:
        for record in pool.map(generate, zip(rows, prepared, strict=True)):
            print(json.dumps(record, ensure_ascii=False), file=out, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "index", "server", "output"):
        p.add_argument("--" + name, required=True)
    p.add_argument("--multistage", action="store_true")
    p.add_argument("--ncm", choices=["native", "original", "auto"], default="native")
    args = p.parse_args()
    replay(
        list(collect(SliceQueryService(repo_root=args.repo, index_path=args.index))),
        args.server,
        args.output,
        staged=args.multistage,
        ncm=args.ncm,
    )
