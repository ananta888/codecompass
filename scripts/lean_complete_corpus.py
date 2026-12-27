"""Recompute source paths, quiz identities and held-out files in the compact edition."""

import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_card_check import ROOT, START, link_lean_modules, original, parse_lean_module  # noqa: E402
from scripts.lean_complete_data import samples, split  # noqa: E402
from scripts.lean_domains import domain  # noqa: E402
from scripts.lean_thousand import cards_from  # noqa: E402


def previous(docs):
    return json.loads((docs / "lean-cards.json").read_text()) + cards_from(docs)


def assemble(source, docs, entries):
    modules = {
        p.relative_to(source).as_posix(): parse_lean_module(p.relative_to(source).as_posix(), p.read_text())
        for p in sorted(source.rglob("*.lean"))
    }
    statements = {s.key: s for m in modules.values() for s in m.symbols if s.kind in {"theorem", "lemma"}}
    prior = previous(docs)
    intro = json.loads((docs / "lean-entry-ids.json").read_text())
    old = {r["key"] for r in prior} | set(intro)
    if len(statements) != 7088 or len(old & statements.keys()) != 1211:
        raise ValueError("snapshot changed")
    if len(entries) != 5877 or set(statements) - old != {r["key"] for r in entries}:
        raise ValueError("missing or reused statement")
    adj = defaultdict(set)
    for edge in link_lean_modules(modules):
        if edge.get("type") == "references":
            adj[edge["source"]].add(edge["target"])
    parent = {START: None}
    todo = deque([START])
    while todo:
        k = todo.popleft()
        for other in sorted(adj[k]):
            if other not in parent:
                parent[other] = k
                todo.append(other)
    if len(set(parent) & set(statements)) != 6346:
        raise ValueError("unexpected graph")
    paths = {s.path: hashlib.sha256((source / s.path).read_bytes()).hexdigest() for s in statements.values()}
    old_paths = {key.split(":")[1] for key in old}
    names = set()
    buckets = defaultdict(list)
    result = []
    for i, r in enumerate(entries, 1201):
        key = r["key"]
        s = statements[key]
        name = s.name
        if name in names:
            name += f" ({Path(s.path).name}, Zeile {s.line})"
        if name in names or r["i"] != i or not r["explanation"].strip():
            raise ValueError(i)
        names.add(name)
        group = domain(s.path)
        stage = "train" if s.path in old_paths else split(s.path)
        row = dict(
            i=i,
            key=key,
            name=name,
            domain=group,
            path=s.path,
            line=s.line,
            url=original(key),
            sha256=paths[s.path],
            explanation=r["explanation"],
            stage=stage,
            linked=key in parent,
        )
        if (i <= 6337) != row["linked"]:
            raise ValueError("reachability order")
        result.append(row)
        buckets[group, stage].append(i)
    for r in result:
        i = r["i"]
        rng = random.Random(i + 731)
        options = [i]
        pool = buckets[r["domain"], r["stage"]]
        for other in rng.sample(pool, len(pool)):
            if len(options) == 4:
                break
            if result[other - 1201]["path"] != r["path"] and other not in options:
                options.append(other)
        if len(options) < 4:
            options += rng.sample([c for c in pool if c not in options], 4 - len(options))
        rng.shuffle(options)
        r["options"] = options
    return (
        result,
        parent,
        dict(
            statements=len(statements),
            linked=len(set(parent) & set(statements)),
            new=len(result),
            sources=len(paths),
            new_by_domain=dict(Counter(r["domain"] for r in result)),
            split=dict(Counter(r["stage"] for r in result)),
            split_files={
                t: len({r["path"] for r in result if r["stage"] == t}) for t in ("train", "validation", "test")
            },
            intro=[key for key in intro if key in statements],
        ),
    )


def validate(rows):
    if len(rows) != 5877 or len({r["key"] for r in rows}) != 5877 or len({r["name"] for r in rows}) != 5877:
        raise ValueError("count or collision")
    seen = {}
    for i, r in enumerate(rows, 1201):
        if i != r["i"] or r["url"] != original(r["key"]) or r["stage"] != seen.setdefault(r["path"], r["stage"]):
            raise ValueError("identity or split")
        opts = r["options"]
        if (
            len(opts) != 4
            or len(set(opts)) != 4
            or i not in opts
            or any(o < 1201 or o > 7077 or rows[o - 1201]["stage"] != r["stage"] for o in opts)
        ):
            raise ValueError("quiz options")
        if len({rows[o - 1201]["explanation"] for o in opts}) != 4:
            raise ValueError("duplicate choice")


def load(docs):
    return [json.loads(line) for j in range(6) for line in (docs / f"lean-complete-{j}.jsonl").read_text().splitlines()]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    docs = ROOT / "docs"
    rows = load(docs)
    validate(rows)
    regenerated, _, report = assemble(args.source, docs, rows)
    if rows != regenerated:
        raise ValueError("source drift")
    if args.output:
        args.output.mkdir(mode=0o700)
        for j in range(59):
            (args.output / f"data{j}.jsonl").write_text(samples(rows[j * 100 : j * 100 + 100]))
    print(json.dumps(report, indent=2, ensure_ascii=False))
