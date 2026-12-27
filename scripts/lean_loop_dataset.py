"""Audit private paired Qwen/Dory traces. Export reviewed training rows only with explicit family splits."""

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_role_traces import fingerprint
from codecompass_slice.lean_roles import effective_temperature
from codecompass_slice.lean_slots import ROLES
from scripts.lean_distill import _encode, _text, _unique, _validate

POLICIES = ("fallback", "alternate")
BITS = "KDBV"


def memory_directory(root, project, model_hash, experiment):
    """Select a process-private directory for non-blind role-memory experiments."""
    if not root.is_absolute() or not re.fullmatch("[a-f0-9]{64}", model_hash):
        raise ValueError("Expected absolute memory root and model digest")
    key = fingerprint([_text(project, 512), model_hash, _text(experiment, 512)])
    for path in (root, root / key):
        path.mkdir(mode=0o700, exist_ok=True)
        if path.is_symlink() or path.stat().st_mode & 0o077:
            raise ValueError("Private experiment directory required")
    return root / key


def read_runs(path):
    def records():
        if path.is_dir():
            for item in sorted(path.glob("*.jsonl")):
                with item.open("rb") as stream:
                    yield from stream
        elif path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                if (
                    archive.namelist().count("candidates.jsonl") != 1
                    or archive.getinfo("candidates.jsonl").file_size > 128 * 1024**2
                ):
                    raise ValueError("Invalid trace archive")
                with archive.open("candidates.jsonl") as stream:
                    yield from stream
        else:
            with path.open("rb") as stream:
                yield from stream

    runs = defaultdict(list)
    for line in records():
        if len(line) > 131072:
            raise ValueError("Oversized trace")
        r = json.loads(line, object_pairs_hook=_unique)
        _validate(r)
        run = runs[r["run_id"]]
        if (
            r["index"] != len(run)
            or r["previous"] != (run[-1]["id"] if run else None)
            or (run and run[0]["task"] != r["task"])
        ):
            raise ValueError("Broken trace")
        run.append(r)
    result = {}
    groups = defaultdict(list)
    for run in runs.values():
        groups[run[0]["task"]].append(run)
    for task, pair in groups.items():
        if len(pair) != 2 or pair[0][-1]["round"] != pair[1][-1]["round"] or pair[0][-1]["round"] > 2:
            raise ValueError("Expected two complete paths ending in the same round")
        if pair[0][-1]["round"] < 2:
            # No actual model divergence. The identical traces are interchangeable.
            pair.sort(key=lambda run: run[0]["run_id"])
            for policy, run in zip(POLICIES, pair, strict=True):
                result[task, policy] = run
        else:
            for run in pair:
                policy = {"qwen": "alternate", "dory": "fallback"}[run[-1]["inference"]["model"]]
                if (task, policy) in result:
                    raise ValueError("Duplicate paired route")
                result[task, policy] = run
    return result


def verify_call(r, call, case, policy):
    role = r["role"]
    opts = r["settings"]
    turn = r["round"]
    retrieval = r["stage"] == "retrieval"
    limit = min(1 if retrieval else 235, opts["limit"])
    args = dict(
        limit=limit,
        temperature=effective_temperature(opts, r["stage"], turn),
        turn=turn,
        thinking=0 if retrieval else opts["thinking"],
    )
    model = "qwen" if turn == 0 or (turn == 2 and policy == "alternate") else "dory"
    if (
        r["manifest"] != case["manifest"]
        or opts != case[policy]["settings"][role]
        or opts["memory"] != "off"
        or any(r[k] != call[k] for k in ("stage", "role", "round"))
        or call["shared"] is not (turn < 2)
        or call["model"] != model
        or call["slot"] != ROLES.index(role)
        or call["lora"] is not None
        or any(
            r["inference"][k] != call[k]
            for k in ("model", "tokens_predicted", "tokens_evaluated", "slot", "lora", "template", "stop_type")
        )
        or fingerprint([role, r["messages"], r["choices"], args]) != call["request_sha256"]
    ):
        raise ValueError("Trace or model routing mismatch")


def physical_calls(runs, case, task):
    seen = {}
    for policy in POLICIES:
        parent = None
        for r, call in zip(runs[task, policy], case[policy]["calls"], strict=True):
            verify_call(r, call, case, policy)
            # Equal requests within or across two real reruns remain distinct.
            pid = fingerprint([task, r["index"], "shared" if call["shared"] else policy, r["id"]])
            if call["shared"] and policy == "alternate":
                first = runs[task, "fallback"][r["index"]]
                pid = fingerprint([task, r["index"], "shared", first["id"]])
                if (
                    pid not in seen
                    or seen[pid]["request"] != call["request_sha256"]
                    or any(first[k] != r[k] for k in ("messages", "inference", "output", "stage", "choices"))
                ):
                    raise ValueError("Shared prefix differs")
                seen[pid]["trace_ids"][policy] = r["id"]
            else:
                seen[pid] = dict(
                    physical_call_id=pid,
                    parent_call_id=parent,
                    trace_ids={policy: r["id"]},
                    task=task,
                    request=call["request_sha256"],
                    role=r["role"],
                    round=r["round"],
                    stage=r["stage"],
                    model=call["model"],
                    temperature=effective_temperature(r["settings"], r["stage"], r["round"]),
                    slot=call["slot"],
                    adapter=call["lora"],
                    shared=call["shared"],
                )
            parent = pid
    if any(v["shared"] and len(v["trace_ids"]) != 2 for v in seen.values()):
        raise ValueError("Incomplete pairing")
    return seen


def bits(grade):
    if not isinstance(grade, dict) or not re.fullmatch("[01]{4}", grade.get("score", "")):
        raise ValueError("Expected four KDBV bits")
    _text(grade.get("note"), 4096)
    return grade["score"]


def compare(graded):
    totals = {key: score.count("1") for key, score in graded.items() if score is not None and key != "critic"}
    delta = {}
    for current, previous in [("first", "initial"), ("alternate", "first"), ("fallback", "first")]:
        if previous in totals and current in totals:
            delta[current] = {
                k: int(n) - int(p) for k, n, p in zip(BITS, graded[current], graded[previous], strict=True)
            }
    return dict(totals=totals, best=[k for k, v in totals.items() if v == max(totals.values())], delta=delta)


def family_map(tasks, plan):
    if not plan:
        return {key: ("unassigned", "holdout") for key in tasks}
    families = plan["tasks"]
    splits = plan["families"]
    if (
        set(families) != set(tasks)
        or set(families.values()) != set(splits)
        or set(splits.values()) - {"train", "validation", "holdout"}
    ):
        raise ValueError("Assign each task to one family and each family to exactly one split")
    return {k: (_text(f, 128), splits[f]) for k, f in families.items()}


def blind_input(r):
    data = json.loads(r["messages"][1]["content"], object_pairs_hook=_unique)
    return dict(question=_text(data["question"], 32768), sources=_text(data["sources"], 32768), draft=r["output"])


def target(r, review):
    decision = review["decision"]
    if decision not in ("approve", "correct", "reject", "grade_only"):
        raise ValueError("Unrecognised review decision")
    _text(review["reviewer"], 256)
    _text(review["version"], 128)
    _text(review["note"], 4096)
    if "adjudication" in review:
        _text(review["adjudication"], 4096)
    if decision in ("reject", "grade_only"):
        return None
    if decision == "approve" and r["stage"] in ("draft", "revision", "independent") and bits(review) != "1111":
        raise ValueError("Incomplete draft cannot be an approved answer")
    answer = _text(review["target"] if decision == "correct" else r["output"], 8192)
    if decision == "correct" and " ".join(answer.split()) == " ".join(r["output"].split()):
        raise ValueError("A correction must change the answer")
    if r["choices"] is not None and answer not in r["choices"]:
        raise ValueError("Target outside allowed choices")
    return answer


def write(path, payload):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(payload)


def export(files, dest, plan, provenance):
    root = dest / "dataset"
    info = {}
    for role in (*ROLES, "grader"):
        for split in ("train", "validation"):
            name = f"{role}/{split}.jsonl"
            examples = files.pop(name, [])
            content = b"".join(_encode(row) + b"\n" for row in examples)
            write(root / name, content)
            info[name] = dict(rows=len(examples), sha256=hashlib.sha256(content).hexdigest())
    manifest = dict(
        schema="codecompass.role_sft.v1",
        files=info,
        split="explicit proof family",
        plan_hash=fingerprint(plan),
        provenance=provenance,
    )
    write(root / "manifest.json", _encode(manifest) + b"\n")
    return info


def build(source, traces, dest, plan=None, reviews=None):
    data = json.loads(source.read_text(encoding="utf-8"), object_pairs_hook=_unique)
    if isinstance(data, list):
        data = {
            "cases": data,
            "rubric": [
                "K = Schluss, D = konkretes Detail, B = belegter Schritt, V = Verlässlichkeit. Jeweils 0 oder 1."
            ],
        }
    cases = {fingerprint(c["q"].strip().casefold()): c for c in data["cases"]}
    runs = read_runs(traces)
    if not cases or len(cases) != len(data["cases"]) or set(runs) != {(t, p) for t in cases for p in POLICIES}:
        raise ValueError("Cases and paired runs differ")
    plan = json.loads(plan.read_text(), object_pairs_hook=_unique) if plan else {}
    pending = json.loads(reviews.read_text(), object_pairs_hook=_unique) if reviews else {}
    families = family_map(cases, plan)
    provenance = dict(
        source=fingerprint(data),
        reviews=fingerprint(pending),
        trace_ids=fingerprint(sorted(row["id"] for run in runs.values() for row in run)),
    )
    files = defaultdict(list)
    excluded = Counter()
    dedup = {}
    rubric = "\n".join(data["rubric"][:5])

    def add(role, split, messages, answer):
        key = fingerprint([role, messages])
        example = dict(messages=[*messages, dict(role="assistant", content=answer)])
        if len(_encode(example)) + 1 > 131072:
            raise ValueError("Oversized training example")
        if key in dedup:
            if dedup[key] != (split, answer):
                raise ValueError("Prompt leakage or conflicting targets")
            if split != "holdout":
                excluded["duplicate_target"] += 1
            return
        dedup[key] = split, answer
        if split != "holdout":
            files[f"{role}/{split}.jsonl"].append(example)

    for task, c in cases.items():
        family, split = families[task]
        rows = {r["id"]: r for p in POLICIES for r in runs[task, p]}
        historical = {}
        fresh = {}
        for pid, link in physical_calls(runs, c, task).items():
            policy, trace_id = next(iter(link["trace_ids"].items()))
            r = rows[trace_id]
            review = pending.pop(pid, None)
            model_info = plan.get("models", {}).get(link["model"], {})
            link.update(
                family=family,
                split=split,
                review=review,
                manifest=c["manifest"],
                source_revision=c["revision"],
                model_sha256=model_info.get("sha256"),
                internal_loops=model_info.get("internal_loops"),
                ncm=r["settings"].get("ncm"),
                rlm=r["settings"].get("rlm"),
                thinking=r["settings"]["thinking"],
                memory=r["settings"]["memory"],
                input_tokens=r["inference"]["tokens_evaluated"],
                output_tokens=r["inference"]["tokens_predicted"],
            )
            files["trace-links.jsonl"].append(link)
            decision = target(r, review) if review is not None else None
            if decision is not None:
                add(r["role"], split, r["messages"], decision)
            excluded_reason = "holdout" if split == "holdout" else "unreviewed" if review is None else "not_approved"
            if decision is None or split == "holdout":
                excluded[excluded_reason] += 1
            if r["stage"] not in ("draft", "revision", "independent"):
                continue
            turn = r["round"]
            key = "critic" if r["stage"] == "independent" else ("initial", "first", policy)[turn]
            artifacts = c[policy]["artifacts"]
            art = artifacts["revisions"][turn - 1] if turn else artifacts[r["role"]]
            item = blind_input(r)
            if item["question"] != c["q"] or r["output"].strip() != art["text"] or key in historical:
                raise ValueError("Mismatched or duplicate draft")
            prior = c.get("review", {}).get(key)
            historical[key] = bits(prior) if prior else None
            fresh[key] = bits(review) if review is not None else None
            files["blind.jsonl"].append(dict(id=pid, **item))
            files["scores.jsonl"].append(
                dict(
                    id=pid,
                    task=task,
                    variant=key,
                    case=c["i"],
                    model=link["model"],
                    round=turn,
                    role=r["role"],
                    historical=prior,
                    independent=review,
                    rejected_by=art["rejected"],
                )
            )
            if prior and review and bits(prior) != bits(review) and not review.get("adjudication"):
                if decision is not None:
                    raise ValueError("Unresolved grade conflict")
                excluded["grader_dispute"] += 1
                continue
            if review is not None:
                prompt = [
                    dict(role="system", content=rubric + "\nGib ausschließlich vier Ziffern in Reihenfolge KDBV aus."),
                    dict(role="user", content=_encode(item).decode()),
                ]
                add("grader", split, prompt, bits(review))
        rounds = len(c["fallback"]["artifacts"]["revisions"])
        if rounds != len(c["alternate"]["artifacts"]["revisions"]) or rounds > 2:
            raise ValueError("Invalid pair length")
        expected = {"initial", "critic"}
        if rounds:
            expected.add("first")
        if rounds == 2:
            expected.update(POLICIES)
        elif c["fallback"]["artifacts"] != c["alternate"]["artifacts"]:
            raise ValueError("Early selection does not match")
        if set(historical) != expected:
            raise ValueError("Missing draft")
        files["round-deltas.jsonl"].append(
            dict(task=task, case=c["i"], historical=compare(historical), independent=compare(fresh))
        )
    if pending:
        raise ValueError("Review does not refer to a physical call")
    files["blind.jsonl"].sort(key=lambda row: row["id"])
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    dest.mkdir(mode=0o700)
    info = export(files, dest, plan, provenance)
    for name, rows in files.items():
        write(dest / name, b"".join(_encode(row) + b"\n" for row in rows))
    links = files["trace-links.jsonl"]
    scores = files["scores.jsonl"]
    counts = {
        role: {s: info[f"{role}/{s}.jsonl"]["rows"] for s in ("train", "validation")} for role in (*ROLES, "grader")
    }
    report = dict(
        schema="codecompass.loop_audit.v1",
        tasks=len(cases),
        physical_calls=len(links),
        path_entries=sum(map(len, runs.values())),
        shared=sum(link["shared"] for link in links),
        by_role=dict(Counter(link["role"] for link in links)),
        by_model=dict(Counter(link["model"] for link in links)),
        historical_grades=sum(bool(s["historical"]) for s in scores),
        independent_kdbv={
            key: [
                sum(
                    int(row["independent"]["score"][i])
                    for row in scores
                    if row["variant"] == key and row["independent"]
                )
                for i in range(4)
            ]
            for key in sorted({s["variant"] for s in scores})
            if any(s["independent"] and s["variant"] == key for s in scores)
        },
        disagreements=sum(
            s["historical"]["score"] != s["independent"]["score"]
            for s in scores
            if s["independent"] and s["historical"]
        ),
        independent_grades=sum(bool(s["independent"]) for s in scores),
        ungraded_critic=sum(s["role"] == "critic" and not s["independent"] for s in scores),
        excluded_role_targets=dict(excluded),
        role_examples=counts,
        split_tasks=dict(Counter(s for _, s in families.values())),
        historical_upper_bound=sum(
            max(d["historical"]["totals"].values(), default=0) for d in files["round-deltas.jsonl"]
        )
        if all(s["historical"] for s in scores if s["role"] == "creator")
        else None,
        training="deferred"
        if not any(all(counts[role].values()) for role in ROLES)
        else "requires separate approval and evaluation",
    )
    write(dest / "audit.json", json.dumps(report, indent=2, sort_keys=True).encode() + b"\n")
    return report


def base_digest(base):
    """Fingerprint a *trusted local* base, including its tokenizer and configuration."""
    if not base.is_dir() or base.is_symlink() or not list(base.glob("*.safetensors")):
        raise ValueError("Expected a local safetensors model")
    if json.loads((base / "config.json").read_text())["model_type"] != "qwen3":
        raise ValueError("Expected a dense Qwen3 base")
    entries = {}
    for path in sorted(base.rglob("*")):
        if path.is_symlink():
            raise ValueError("Model contains a symlink")
        if path.is_file():
            with path.open("rb") as stream:
                entries[path.relative_to(base).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return fingerprint(entries)


def preflight(root, role, base, policy):
    """No training or model loading here. Verify the approved role, base, data and experiment budget."""
    if role not in ROLES or policy.get("role") != role:
        raise ValueError("Role mismatch")
    if not all(
        policy.get(k) is True for k in ("data_rights", "model_rights", "budget_confirmed", "heldout_test_reserved")
    ):
        raise ValueError("Incomplete training approvals")
    meta = json.loads((root / "manifest.json").read_text(), object_pairs_hook=_unique)
    if (
        meta["schema"] != "codecompass.role_sft.v1"
        or meta["split"] != "explicit proof family"
        or fingerprint(meta) != policy.get("manifest_sha256")
    ):
        raise ValueError("Dataset mismatch")
    seen = set()
    for split in ("train", "validation"):
        name = f"{role}/{split}.jsonl"
        path = root / name
        expected = policy.get("minimum_" + split)
        if type(expected) is not int or expected < 1 or path.is_symlink():
            raise ValueError("Invalid training policy or dataset path")
        raw = path.read_bytes()
        rows = raw.splitlines()
        if len(rows) < expected or meta["files"][name] != dict(rows=len(rows), sha256=hashlib.sha256(raw).hexdigest()):
            raise ValueError("Dataset changed or insufficient reviewed examples")
        for line in rows:
            messages = json.loads(line, object_pairs_hook=_unique)["messages"]
            key = fingerprint(messages[:2])
            if key in seen:
                raise ValueError("Duplicate or leaked prompt")
            seen.add(key)
    if base_digest(base) != policy.get("base_sha256"):
        raise ValueError("Wrong student base")
    return dict(status="preflight_passed", role=role, examples=len(seen))


if __name__ == "__main__" and sys.argv[1:2] == ["preflight"]:
    parser = argparse.ArgumentParser(description=preflight.__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("base", type=Path)
    parser.add_argument("policy", type=Path)
    args = parser.parse_args(sys.argv[2:])
    print(
        json.dumps(
            preflight(
                args.dataset, args.role, args.base, json.loads(args.policy.read_text(), object_pairs_hook=_unique)
            )
        )
    )
elif __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "traces", "dest"):
        parser.add_argument(key, type=Path)
    for key in ("plan", "reviews"):
        parser.add_argument("--" + key, type=Path)
    print(json.dumps(build(**vars(parser.parse_args()))))
