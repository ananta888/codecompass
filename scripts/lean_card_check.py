"""Audit card identities, textual paths, checks and public development splits."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict, deque
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from codecompass_slice.lean_symbols import link_lean_modules, parse_lean_module  # noqa: E402
from scripts.lean_domains import domain  # noqa: E402

REVISION = "72fead102f663d5c7a407964a13dc0cf9d977207"
START = "lean:Main.lean:6::riemannZeta_eq_zero_re"
DOMAINS = {
    "final": "FinalChecks",
    "analytic": "AnalyticChecks",
    "arithmetic": "ArithmeticChecks",
    "construction": "ConstructionChecks",
}


def original(key):
    path, n = key.split("::")[0].removeprefix("lean:").rsplit(":", 1)
    return f"https://github.com/lsernau/grh-lean/blob/{REVISION}/grh-compact/src/{quote(path)}#L{int(n)}"


def rows(cards):
    for j, group in enumerate(DOMAINS):
        data = []
        subset = [x for x in cards if x["domain"] == group]
        for k, r in enumerate(subset):
            data.append(
                dict(i=r["id"], split="train1" if k < 25 else "train2", question=r["question"], answer=r["explanation"])
            )
            if k % 10 in (3, 7):
                data.append(
                    dict(
                        i=1000 + r["id"],
                        split="validation" if k % 10 == 3 else "test",
                        question=r["test"],
                        answer=r["answer"],
                    )
                )
        yield j, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data)


def check(cards, docs):
    if [r["id"] for r in cards] != list(range(1, 201)):
        raise ValueError("Missing card")
    for key in ["key", "question", "explanation", "test"]:
        if len({r[key].strip() for r in cards if r[key].strip()}) != 200:
            raise ValueError("Empty or repeated " + key)
    for r in cards:
        i = r["id"]
        ns = DOMAINS[r["domain"]]
        if r["domain"] != list(DOMAINS)[(i - 1) // 50] or not r["answer"].strip():
            raise ValueError("Card mismatch")
        code = (docs / (ns + ".lean")).read_text().splitlines()
        if not code[r["check_line"] - 1].startswith(f"theorem card{i:03} "):
            raise ValueError("Check mismatch")
        path = r["path_from_root"]
        if path[0] != START or path[-1] != r["key"] or len(set(path)) != len(path) or original(r["key"]) != r["url"]:
            raise ValueError("Bad path")
    return len({r["key"].split("::")[0].rsplit(":", 1)[0] for r in cards})


def graph(cards, root):
    modules = {
        p.relative_to(root).as_posix(): parse_lean_module(p.relative_to(root).as_posix(), p.read_text())
        for p in root.rglob("*.lean")
    }
    syms = {s.key: s for m in modules.values() for s in m.symbols}
    graph = defaultdict(set)
    for e in link_lean_modules(modules):
        if e.get("type") == "references":
            graph[e["source"]].add(e["target"])
    q = deque([START])
    reached = {START}
    while q:
        k = q.popleft()
        for t in graph[k] - reached:
            reached.add(t)
            q.append(t)
    proofs = {k for k, s in syms.items() if s.kind in ("theorem", "lemma")}
    for r in cards:
        path = r["path_from_root"]
        key = r["key"]
        if key not in proofs or any(b not in graph[a] for a, b in zip(path, path[1:])):
            raise ValueError("Missing reference")
        if (
            domain(syms[key].path) != r["domain"]
            or hashlib.sha256((root / syms[key].path).read_bytes()).hexdigest() != r["sha256"]
        ):
            raise ValueError("Source drift")
    return dict(
        files=len(modules),
        declarations=len(syms),
        statements=len(proofs),
        reachable=len(proofs & reached),
        by_domain=dict(Counter(domain(syms[k].path) for k in proofs & reached)),
    )


def verify_lean(docs):
    audit = {}
    with tempfile.TemporaryDirectory() as d:
        for j, ns in enumerate(DOMAINS.values()):
            src = (docs / (ns + ".lean")).read_text()
            if re.search(r"\b(sorry|axiom|admit|native_decide)\b", src):
                raise ValueError("Unexpected proof escape")
            path = Path(d) / (ns + ".lean")
            path.write_text(
                src + "\n" + "".join(f"#print axioms {ns}.card{i:03}\n" for i in range(50 * j + 1, 50 * j + 51))
            )
            result = subprocess.run(
                ["lean", "-DwarningAsError=true", str(path)], capture_output=True, text=True, timeout=120
            )
            if result.returncode:
                raise ValueError(result.stdout + result.stderr)
            for line in result.stdout.splitlines():
                match = re.fullmatch(r"'([\w.]+)' (?:does not depend on any axioms|depends on axioms: \[(.*)\])", line)
                if not match:
                    raise ValueError(line)
                axioms = match[2].split(", ") if match[2] else []
                if set(axioms) - {"propext", "Quot.sound", "Classical.choice"}:
                    raise ValueError(axioms)
                audit[match[1]] = axioms
    if len(audit) != 200:
        raise ValueError("Missing checks")
    return audit


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path)
    p.add_argument("--lean", action="store_true")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    docs = ROOT / "docs"
    cards = json.loads((docs / "lean-cards.json").read_text())
    result = dict(card_files=check(cards, docs))
    if args.repo:
        result.update(graph(cards, args.repo))
    if args.lean:
        result["example_axioms"] = verify_lean(docs)
    if args.output:
        args.output.mkdir(mode=0o700)
        for j, body in rows(cards):
            (args.output / f"data26{j}.jsonl").write_text(body, encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
