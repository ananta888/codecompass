"""Audit paired runs without treating host approval as ground truth."""

import argparse
import json
from collections import Counter
from pathlib import Path


def ratio(a, b):
    return a / b if b else None


def summarize(rows):
    if not rows or len({r["key"] for r in rows}) != len(rows):
        raise ValueError("Empty or duplicate cases")
    result = {"questions": len(rows)}
    actual = Counter()
    for policy in ("alternate", "fallback"):
        usage = Counter()
        reasons = Counter()
        votes = Counter()
        selected = []
        misses = []
        for row in rows:
            arm = row[policy]
            if (
                arm["manifest_hash"] != row["manifest"]
                or arm["verification"]["scope"] != "dependency_graph_only"
                or arm["answer_verified"]
            ):
                raise ValueError("Source or verification mismatch")
            shared = []
            for call in arm["calls"]:
                turn = call["round"]
                model = "qwen" if turn == 0 or (turn == 2 and policy == "alternate") else "dory"
                if turn not in (0, 1, 2) or call["model"] != model or call["shared"] != (turn < 2):
                    raise ValueError("Unexpected route")
                if turn < 2:
                    shared.append(call)
                counts = dict(calls=1, inputs=call["tokens_evaluated"], outputs=call["tokens_predicted"])
                usage.update(counts)
                if turn == 2 or policy == "fallback":
                    actual.update(counts)
            if arm["calls"][: len(shared)] != shared or shared != [c for c in row["fallback"]["calls"] if c["shared"]]:
                raise ValueError("Shared prefix mismatch")
            for field in ("tokens_evaluated", "tokens_predicted"):
                if sum(c[field] for c in arm["calls"]) != arm[field]:
                    raise ValueError("Token count mismatch")
            art = arm["artifacts"]
            candidates = [art["creator"], *art["revisions"]]
            if arm["status"] == "selected":
                chosen = art["critic"] if arm["selected"] == "critic" else candidates[-1]
                if (
                    arm["selected"] not in ("creator", "critic")
                    or chosen["rejected"]
                    or chosen["text"] != arm["content"]
                ):
                    raise ValueError("Release bypassed selection")
                selected.append(row["i"])
            elif arm["status"] != "abstained" or arm["selected"]:
                raise ValueError("Unexpected status")
            reasons.update([candidates[-1]["rejected"] or "selected"])
            for v in art.get("verdicts", []):
                votes[v["role"] + "." + v["vote"]] += 1
                if v["host_error"]:
                    votes["host." + v["host_error"]] += 1
            if row["diverged"] != any(c["round"] == 2 for c in arm["calls"]):
                raise ValueError("Wrong divergence flag")
            if not row["diverged"]:
                misses.append(row["i"])
        result[policy] = dict(
            usage=usage,
            selected=sorted(selected),
            coverage=ratio(len(selected), len(rows)),
            last_creator=reasons,
            votes=votes,
            ended_before_split=sorted(misses),
        )
    result["physical"] = actual
    return result


def compare(before, after):
    def identity(r):
        return r["q"], r["manifest"], r["revision"], r["ids"]

    if {r["key"]: identity(r) for r in before} != {r["key"]: identity(r) for r in after}:
        raise ValueError("Questions or evidence changed")
    return dict(schema="codecompass.lean_review_report.v1", before=summarize(before), after=summarize(after))


def load(path):
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return [json.loads(line) for line in raw.splitlines()]
    if isinstance(data, list):
        return data
    return data["cases"] if "cases" in data else [data]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline")
    p.add_argument("current")
    args = p.parse_args()
    print(json.dumps(compare(load(args.baseline), load(args.current)), indent=2))
