"""Blinded lexical matching in critic and verifier slots on one local server.

Both models get identical normalized field pairs. Source absence is explicit.
The answer key, case number, generating model and other role's votes stay outside
the prompts. This diagnostic is deliberately easier than reasoning about a proof.
"""

import argparse
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from codecompass_slice.lean_recursive import _chat  # noqa: E402
from codecompass_slice.lean_role_traces import fingerprint  # noqa: E402
from codecompass_slice.lean_roles import _messages  # noqa: E402
from codecompass_slice.lean_slots import ROLES, IsolatedSlots  # noqa: E402
from scripts.lean_claims import run  # noqa: E402

LABELS = {"0": "contradicted", "1": "supported", "2": "insufficient_evidence"}
JUDGES = ("critic", "verifier")
SYSTEM = "Vergleiche den vorgeschlagenen Lean-Text exakt mit dem Quelltext. Auch ein einzelnes anderes Zeichen zählt."
VOTE = "Antworte nur mit einer Ziffer. 0 = Texte verschieden, 1 = Texte identisch, 2 = Quelltext fehlt (null)."


def prepare(report, seed):
    if report["scope"] != "lexical_source_only":
        raise ValueError("Expected lexical controls")
    tasks = []
    for case in report["cases"]:
        for probe in case["controls"]:
            source = case["levels"]["literal"] if probe["gold"] != "insufficient_evidence" else None
            proposed = probe["expected"]
            actual = "2" if source is None else "1" if source == proposed else "0"
            if LABELS[actual] != probe["gold"]:
                raise ValueError("Inconsistent literal control")
            text = json.dumps(dict(Quelltext=source, Vorschlag=proposed), ensure_ascii=False)
            for role in JUDGES:
                messages = _messages(role, _chat(SYSTEM, text + "\n" + VOTE))
                tasks.append((case["i"], role, actual, messages))
    random.Random(seed).shuffle(tasks)
    return tasks


def metrics(rows):
    matrix = {gold: dict.fromkeys(LABELS, 0) for gold in LABELS}
    for row in rows:
        matrix[row["gold"]][row["vote"]] += 1
    total = len(rows)
    correct = sum(matrix[k][k] for k in LABELS)
    released = sum(m["1"] for m in matrix.values())

    def fraction(n, d):
        return n / d if d else None

    return dict(
        n=total,
        correct=correct,
        accuracy=fraction(correct, total),
        gold_by_vote=matrix,
        true_rejected=matrix["1"]["0"] + matrix["1"]["2"],
        false_accepted=matrix["0"]["1"],
        missing_accepted=matrix["2"]["1"],
        correct_abstentions=matrix["2"]["2"],
        release_count=released,
        release_precision=fraction(matrix["1"]["1"], released),
        coverage=fraction(released, total),
        tokens_evaluated=sum(r["tokens_evaluated"] for r in rows),
        tokens_predicted=sum(r["tokens_predicted"] for r in rows),
    )


def evaluate(server, report, model, *, seed=42, workers=3):
    tasks = prepare(report, seed)

    def judge(item):
        i, role, gold, messages = item
        result = server.request(role, messages, list(LABELS), limit=1, temperature=0)
        if result["model"] != model or result["slot"] != ROLES.index(role) or result["content"] not in LABELS:
            raise RuntimeError("Invalid blind control response")
        return dict(
            i=i,
            role=role,
            gold=gold,
            vote=result["content"],
            slot=result["slot"],
            prompt_sha256=fingerprint(messages),
            tokens_evaluated=result["tokens_evaluated"],
            tokens_predicted=result["tokens_predicted"],
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(judge, tasks))
    return dict(
        schema="codecompass.lean_blind_controls.v1",
        scope="lexical_source_only",
        answer_verified=False,
        model=model,
        revision=report["revision"],
        order_seed=seed,
        workers=workers,
        temperature=0,
        labels=LABELS,
        by_role={role: metrics([r for r in rows if r["role"] == role]) for role in JUDGES},
        total=metrics(rows),
        calls=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--pairs", type=Path, default=ROOT / "docs/lean-dory-answers.json")
    parser.add_argument("--model", choices=["qwen", "dory"], required=True, help="Must match server alias")
    parser.add_argument("--server", required=True)
    parser.add_argument("--workers", type=int, choices=[1, 2, 3], default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path")
    report = run(args.repo, json.loads(args.pairs.read_text(encoding="utf-8")))
    template = "dory2" if args.model == "dory" else "qwen3"
    routes = {r: dict(model=args.model, template=template) for r in ROLES}
    with IsolatedSlots(args.server, routes=routes) as server:
        result = evaluate(server, report, args.model, seed=args.seed, workers=args.workers)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        print(file=file)
    print(json.dumps(result["by_role"]))


if __name__ == "__main__":
    main()
