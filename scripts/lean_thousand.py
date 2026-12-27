"""Reproduce the 1,000-card extension audit and materialize development splits."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_card_check import ROOT, START, graph, original  # noqa: E402
from scripts.lean_domains import DOMAINS  # noqa: E402


def cards_from(docs):
    return [card for group in DOMAINS for card in json.loads((docs / f"lean-1000-{group}.json").read_text())]


def rows(group):
    items = []
    for k, r in enumerate(group):
        items.append(
            dict(i=r["id"], split="train1" if k < 63 else "train2", question=r["question"], answer=r["explanation"])
        )
        if k % 10 in (3, 7):
            items.append(
                dict(
                    i=5000 + r["id"],
                    split="validation" if k % 10 == 3 else "test",
                    question=r["test"],
                    answer=r["answer"],
                )
            )
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items)


def check(cards, docs):
    old = json.loads((docs / "lean-cards.json").read_text())
    first = json.loads((docs / "lean-entry-ids.json").read_text())
    prior = {r["key"] for r in old} | set(first)
    if len(prior) != 212 or len(cards) != 1000 or [r["id"] for r in cards] != list(range(201, 1201)):
        raise ValueError("card count")
    if prior.intersection(r["key"] for r in cards) or len({r["key"].split("::")[-1] for r in cards}) != 1000:
        raise ValueError("duplicate or reused statement")
    for field in ("question", "test", "explanation", "key"):
        if len({r[field].strip() for r in cards if r[field].strip()}) != 1000:
            raise ValueError(field)
    checks = {}
    for j, g in enumerate(DOMAINS):
        src = (docs / f"Quiz{j}.lean").read_text()
        if re.search(r"\b(sorry|axiom|admit|native_decide)\b", src):
            raise ValueError("unexpected proof escape")
        found = {
            int(m[1]): n for n, line in enumerate(src.splitlines(), 1) if (m := re.match(r"^theorem card(\d+)\b", line))
        }
        for r in cards[j * 125 : (j + 1) * 125]:
            path = r["path_from_root"]
            if (
                r["domain"] != g
                or not r["answer"].strip()
                or r["url"] != original(r["key"])
                or path[0] != START
                or path[-1] != r["key"]
                or len(set(path)) != len(path)
                or r["check_line"] != found.get(r["id"])
            ):
                raise ValueError(r["id"])
        if any((i - 201) // 125 != j for i in found):
            raise ValueError("misplaced example")
        checks[j] = sorted(found)
    return checks


def audit(docs, checks):
    results = {}
    with tempfile.TemporaryDirectory() as d:
        for j, ids in checks.items():
            name = f"Quiz{j}"
            p = Path(d) / f"{name}.lean"
            p.write_text((docs / p.name).read_text() + "\n" + "".join(f"#print axioms {name}.card{i}\n" for i in ids))
            out = subprocess.run(["lean", "-DwarningAsError=true", str(p)], text=True, capture_output=True, timeout=120)
            if out.returncode:
                raise ValueError(out.stdout + out.stderr)
            for line, i in zip(out.stdout.splitlines(), ids, strict=True):
                key = f"{name}.card{i}"
                m = re.fullmatch(
                    r"'" + re.escape(key) + r"' (?:does not depend on any axioms|depends on axioms: \[(.*)\])", line
                )
                if not m:
                    raise ValueError(line)
                values = m[1].split(", ") if m[1] else []
                if set(values) - {"propext", "Quot.sound", "Classical.choice"}:
                    raise ValueError(values)
                results[key] = values
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    docs = ROOT / "docs"
    t = time.perf_counter()
    cards = cards_from(docs)
    checks = check(cards, docs)
    report = graph(cards, args.repo)
    report["files_touched"] = len({r["key"].split(":")[1] for r in cards})
    middle = time.perf_counter()
    report["example_axioms"] = audit(docs, checks)
    report.update(graph_s=middle - t, lean_s=time.perf_counter() - middle)
    if args.output:
        args.output.mkdir(mode=0o700)
        for j in range(8):
            (args.output / f"data27{j}.jsonl").write_text(rows(cards[j * 125 : (j + 1) * 125]))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
