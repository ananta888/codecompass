"""Paired Qwen → Dory → Qwen and Qwen → Dory → Dory trials on the Lean hard set."""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_ncm import plans
from codecompass_slice.lean_role_context import verification_session
from codecompass_slice.lean_role_traces import fingerprint
from codecompass_slice.lean_roles import _pipeline, role_config
from codecompass_slice.lean_slots import ROLES, IsolatedSlots
from scripts.lean_recursive_benchmark import SliceQueryService, collect


def _settings():
    creator = dict(retries=2, evidence_review=os.getenv("CODECOMPASS_LEAN_REVIEW_V2") == "1")
    if "CODECOMPASS_THIRD_TEMPERATURE" in os.environ:
        creator["third_temperature"] = float(os.environ["CODECOMPASS_THIRD_TEMPERATURE"])
    return role_config({"creator": creator})


def routes(qwen, dory, policy):
    if policy not in ("alternate", "fallback") or qwen.rstrip("/") == dory.rstrip("/"):
        raise ValueError("Choose distinct Qwen and Dory servers and a valid policy")
    config = {role: dict(server=qwen, model="qwen") for role in ROLES}
    for role in ROLES[1:]:
        config[role].update(switch=policy, secondary=dict(model="dory", template="dory2", server=dory))
    return config


class PairedCalls:
    """Reuse only identical model responses on the common path. Never transfer a KV state."""

    def __init__(self, client, policy, common):
        self.client, self.policy, self.common = client, policy, common
        self.cursor = 0
        self.usage = []

    def request(self, role, messages, choices, **kw):
        turn = kw["turn"]
        digest = fingerprint([role, messages, choices, kw])
        model = "qwen" if turn == 0 or (turn == 2 and self.policy == "alternate") else "dory"
        if turn < 2 and self.policy == "alternate":
            if self.cursor >= len(self.common) or self.common[self.cursor][0] != digest:
                raise RuntimeError("The paired inputs diverged before the split")
            _, response, seconds = self.common[self.cursor]
            self.cursor += 1
        else:
            start = time.monotonic()
            response = self.client.request(role, messages, choices, **kw)
            seconds = time.monotonic() - start
            if turn < 2:
                self.common.append((digest, response, seconds))
        if response.get("model") != model:
            raise RuntimeError("Unexpected model in paired trial")
        self.usage.append(dict(round=turn, request_sha256=digest, elapsed_s=round(seconds, 4), shared=turn < 2))
        return response.copy()


def pair(row, plan, clients):
    common = []
    result = {k: row[k] for k in ("i", "key", "q", "ids", "manifest", "revision")}
    settings = _settings()
    with verification_session():
        for policy in ("fallback", "alternate"):
            calls = PairedCalls(clients[policy], policy, common)
            out = _pipeline(row["reply"], settings, calls, {"auto": plan})
            if policy == "alternate" and calls.cursor != len(common):
                raise RuntimeError("Unconsumed common inputs")
            for c, usage in zip(out["calls"], calls.usage, strict=True):
                c.update(usage)
            result[policy] = out
    result["diverged"] = any(c["round"] == 2 for c in result["alternate"]["calls"])
    return result


def compare(rows, qwen, dory, output, workers=3):
    if os.environ.get("CODECOMPASS_ROLE_TRACES"):
        raise ValueError("Keep paired evaluation runs separate from training traces")
    prepared = plans([r["reply"] for r in rows], "auto")
    with (
        IsolatedSlots(qwen, routes=routes(qwen, dory, "fallback")) as fallback,
        IsolatedSlots(qwen, routes=routes(qwen, dory, "alternate")) as alternate,
        Path(output).open("x", encoding="utf-8") as stream,
        ThreadPoolExecutor(workers) as pool,
    ):
        clients = dict(fallback=fallback, alternate=alternate)
        futures = [pool.submit(pair, row, plan, clients) for row, plan in zip(rows, prepared, strict=True)]
        for future in as_completed(futures):
            record = future.result()
            print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)
            print(record["key"], record["alternate"]["status"], record["fallback"]["status"], flush=True)


class _PrefixComplete(Exception):
    pass


class _FirstRound:
    def __init__(self, client, records, capture):
        self.client, self.records, self.capture = client, records, capture
        self.pos = 0

    def request(self, role, messages, choices, **kw):
        if kw["turn"] > 0:
            if self.capture:
                raise _PrefixComplete
            return self.client.request(role, messages, choices, **kw)
        key = fingerprint([role, messages, choices, kw])
        if self.capture:
            before = time.monotonic()
            out = self.client.request(role, messages, choices, **kw)
            self.records.append((key, out, time.monotonic() - before))
        if self.pos >= len(self.records) or self.records[self.pos][0] != key:
            raise RuntimeError("Initial Qwen input mismatch")
        out = self.records[self.pos][1]
        self.pos += 1
        return out.copy()


def staged_question(stage, row, client, prior=None, plan=None):
    """Run one stage against one server. Recheck every input across stage boundaries."""
    settings = _settings()
    meta = {k: row[k] for k in ("i", "key", "q", "ids", "manifest", "revision")}
    task = fingerprint(row["reply"])
    if stage == "initial":
        records = []
        initial = _FirstRound(client, records, True)
        with verification_session():
            try:
                _pipeline(row["reply"], settings, initial, {"auto": plan})
            except _PrefixComplete:
                pass
        return dict(meta, phase=stage, task=task, plan=plan, common=records)
    if (
        stage not in ("fallback", "alternate")
        or not prior
        or prior["task"] != task
        or prior["phase"] != ("initial" if stage == "fallback" else "fallback")
    ):
        raise ValueError("Wrong question, source or stage")
    plan = prior["plan"]
    if stage == "fallback":
        replay = _FirstRound(client, prior["common"], False)
        calls = PairedCalls(replay, stage, [])
    else:
        calls = PairedCalls(client, stage, prior["common"])
    with verification_session():
        out = _pipeline(row["reply"], settings, calls, {"auto": plan})
    used = replay.pos if stage == "fallback" else calls.cursor
    if used != len(prior["common"]):
        raise RuntimeError("Incomplete input replay")
    if stage == "fallback":
        calls.common[:used] = prior["common"]
        for usage, record in zip(calls.usage[:used], prior["common"], strict=True):
            usage["elapsed_s"] = round(record[2], 4)
    for c, u in zip(out["calls"], calls.usage, strict=True):
        c.update(u)
    if stage == "fallback":
        return dict(meta, phase=stage, task=task, plan=plan, common=calls.common, fallback=out)
    return dict(meta, fallback=prior["fallback"], alternate=out, diverged=any(u["round"] == 2 for u in calls.usage))


def staged(rows, stage, previous, endpoint, output, workers):
    if os.environ.get("CODECOMPASS_ROLE_TRACES"):
        raise ValueError("Keep evaluation separate from training")
    if stage == "initial":
        if previous:
            raise ValueError("Initial stage cannot read a previous run")
        inputs = [(r, None, p) for r, p in zip(rows, plans([r["reply"] for r in rows], "auto"), strict=True)]
    else:
        if not previous:
            raise ValueError("Missing previous stage")
        with Path(previous).open(encoding="utf-8") as stream:
            records = list(map(json.loads, stream))
        lookup = {r["key"]: r for r in records}
        if len(lookup) != len(records) or set(lookup) != {r["key"] for r in rows}:
            raise ValueError("Missing or repeated question")
        inputs = [(r, lookup[r["key"]], None) for r in rows]
    profile = dict(model="dory", template="dory2") if stage == "fallback" else dict(model="qwen")
    with (
        IsolatedSlots(endpoint, routes={r: profile for r in ROLES}) as client,
        Path(output).open("x", encoding="utf-8") as stream,
        ThreadPoolExecutor(workers) as pool,
    ):
        futures = [pool.submit(staged_question, stage, row, client, prev, plan) for row, prev, plan in inputs]
        for future in as_completed(futures):
            record = future.result()
            print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)
            print(record["key"], stage, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "index", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--qwen", default="http://127.0.0.1:18755")
    parser.add_argument("--dory", default="http://127.0.0.1:18756")
    parser.add_argument("--stage", choices=("initial", "fallback", "alternate"))
    parser.add_argument("--previous")
    args = parser.parse_args()
    rows = list(collect(SliceQueryService(repo_root=args.repo, index_path=args.index)))
    if args.stage:
        staged(
            rows,
            args.stage,
            args.previous,
            args.dory if args.stage == "fallback" else args.qwen,
            args.output,
            args.workers,
        )
    elif args.previous:
        parser.error("--previous requires --stage")
    else:
        compare(rows, args.qwen, args.dory, args.output, args.workers)
