"""Audit exact source fragments in historical role inputs. No answer text is published."""

import argparse
import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from codecompass_slice.lean_claims import Snapshot  # noqa: E402
from codecompass_slice.lean_role_context import _short, _tree  # noqa: E402
from codecompass_slice.lean_role_traces import fingerprint  # noqa: E402
from scripts.lean_claims import REVISION  # noqa: E402
from scripts.lean_distill import _unique, _validate  # noqa: E402

# Exploratory fragments, relative UTF-8 byte intervals in the first two retrieved
# declarations. These are deliberately independent of any post-hoc answer grades.
FRAGMENTS = {
    1: ([(59, 76)], (49, 79)),
    2: ([(49, 79)], (34, 67)),
    3: ([(1029, 1060)], (79, 89)),
    4: ([(1302, 1317)], (55, 67)),
    5: ([(90, 119), (837, 856), (1479, 1508)], (62, 81)),
    6: ([(336, 368), (457, 483)], (84, 92)),
    7: ([(156, 181)], (40, 50)),
    8: ([(99, 124)], (56, 81)),
    9: ([(40, 50), (343, 368)], (58, 68)),
    10: ([(61, 68)], (50, 79)),
    11: ([(75, 87)], (50, 79)),
    12: ([(108, 126), (128, 145), (151, 164)], (70, 101)),
}
ROLES = ("planner", "creator", "critic", "verifier")


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def read_views(archive):
    """Use only the sources field. Questions, drafts and reviewer feedback do not count."""
    views = {}
    previous = {}
    counts = Counter()
    with zipfile.ZipFile(archive) as z:
        if z.namelist().count("candidates.jsonl") != 1 or z.getinfo("candidates.jsonl").file_size > 32_000_000:
            raise ValueError("Expected bounded candidate archive")
        with z.open("candidates.jsonl") as stream:
            while line := stream.readline(131073):
                if len(line) > 131072:
                    raise ValueError("Oversized training trace")
                row = json.loads(line, object_pairs_hook=_unique)
                _validate(row)
                run = row["run_id"]
                prev, idx = previous.get(run, (None, 0))
                if row["previous"] != prev or row["index"] != idx:
                    raise ValueError("Trace order mismatch")
                previous[run] = (row["id"], idx + 1)
                counts["trace_entries"] += 1
                if row["stage"] == "retrieval":
                    counts["selector_entries"] += 1
                    continue
                payload = json.loads(row["messages"][1]["content"], object_pairs_hook=_unique)
                task = fingerprint(payload["question"].strip().casefold())
                if task != row["task"] or not isinstance(payload["sources"], str):
                    raise ValueError("Missing or mismatched task")
                key = (task, row["manifest"], row["role"])
                if views.setdefault(key, payload["sources"]) != payload["sources"]:
                    raise ValueError("Different role payloads cannot be collapsed")
                counts["rendered_entries"] += 1
    counts.update(unique_role_views=len(views), trace_runs=len(previous))
    return views, counts


def render(chain, role, plan, actual):
    """Build the unshortened and shortened fields, require byte-for-byte replay."""
    tree = _tree(chain, role, plan["ncm"])
    visits = plan["visited"]
    fields = {r["number"]: r["facet"] for r in plan["trace"]}
    selected = {1: tree[1]["label"] + "\n" + tree[1]["overview"]}
    rendered = {1: _short(selected[1], 1000)}
    space = (2350 - len(rendered[1])) // max(1, len(visits) - 1)
    for i in visits[1:]:
        item = tree[i]
        selected[i] = item["label"] + " — " + item["facets"][fields.get(i, 0)]
        rendered[i] = _short(selected[i], space - 1)
    if "\n".join(rendered.values()) != actual:
        raise ValueError("Archived source view differs from replay")
    return selected, rendered


def locate(fragment, node, selected, rendered):
    """Track only in the intended declaration, including cases of later reappearance."""
    number = node["number"]
    in_node = any(fragment in node[k] for k in ("statement", "body"))
    in_steps = any(fragment in step["text"] for step in node["steps"])
    selected_text = selected.get(number, "")
    shown = rendered.get(number, "")
    present = fragment in shown
    if not in_node:
        stage = "chain_fields"
    elif number not in selected:
        stage = "not_visited"
    elif fragment not in selected_text:
        stage = "field_selection"
    elif not present:
        stage = "render_limit"
    else:
        stage = "visible"
    return dict(
        first_loss=stage,
        visible=present,
        also_in_steps=in_steps,
        other_source_only=not present and any(fragment in s for i, s in rendered.items() if i != number),
        shortened=len(shown) < len(selected_text),
    )


def analyze(repo, index, rows, pairs, archive):
    views, counts = read_views(archive)
    snapshot = Snapshot(repo, "lsernau/grh-lean", REVISION)
    indexed = {
        node["id"]: node["provenance"]["manifest_hash"]
        for node in index["semantic_nodes"]
        if node.get("language") == "lean"
    }
    cases = {c["i"]: c for c in pairs["cases"]}
    if sorted(r["i"] for r in rows) != sorted(FRAGMENTS):
        raise ValueError("Expected all original tasks")
    losses = {role: Counter() for role in ROLES}
    results = []
    for row in sorted(rows, key=lambda r: r["i"]):
        i = row["i"]
        case = cases[i]
        if any(case[k] != row[k] for k in ("q", "manifest", "ids", "revision")) or row["revision"] != REVISION:
            raise ValueError("Different task or revision")
        chain = row["reply"]["lean_chain"]
        task = fingerprint(row["q"].strip().casefold())
        by_role = {}
        for role in ROLES:
            view = views.pop((task, row["manifest"], role))
            by_role[role] = render(chain, role, case["alternate"]["roles"][role], view)
        primary, secondary = FRAGMENTS[i]
        for number, intervals in [(1, primary), (2, [secondary])]:
            key = row["ids"][number - 1]
            n = next(n for n in chain["nodes"] if n["number"] == number)
            evidence = snapshot.read(key)
            span = evidence.span
            if (
                n["id"] != key
                or n["sha256"] != span.file_sha256
                or span.truncated
                or indexed.get(key) != row["manifest"]
                or row["reply"]["manifest_hash"] != row["manifest"]
            ):
                raise ValueError("Source, index or retrieved node changed")
            for start, end in intervals:
                piece = evidence.text.encode()[start:end]
                if len(piece) != end - start or not piece:
                    raise ValueError("Missing fragment")
                fragment = piece.decode()
                roles = {}
                for role, (selected, rendered) in by_role.items():
                    state = locate(fragment, n, selected, rendered)
                    losses[role][state["first_loss"]] += 1
                    roles[role] = state
                results.append(
                    dict(
                        i=i,
                        rank=number,
                        source_id=span.id,
                        start=span.start + start,
                        end=span.start + end,
                        fragment_sha256=digest(fragment),
                        roles=roles,
                    )
                )
    if views:
        raise ValueError("Unexpected additional questions or roles")
    return dict(
        schema="codecompass.lean_visibility.v1",
        revision=REVISION,
        scope="exact_fragments_only",
        questions=len(rows),
        counts=counts,
        fragments=len(results),
        by_role=losses,
        other_source_only={role: sum(p["roles"][role]["other_source_only"] for p in results) for role in ROLES},
        visible_in_steps_but_not_role_fields=sum(
            p["roles"]["creator"]["also_in_steps"] and p["roles"]["creator"]["first_loss"] == "chain_fields"
            for p in results
        ),
        finalizer_views=0,
        probes=results,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "index", "archive", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--rows", type=Path)
    parser.add_argument("--pairs", type=Path, default=ROOT / "docs/lean-dory-answers.json")
    args = parser.parse_args()
    if args.rows:
        rows = json.loads(args.rows.read_text(encoding="utf-8"))
    else:
        from scripts.lean_recursive_benchmark import SliceQueryService, collect

        rows = list(collect(SliceQueryService(repo_root=args.repo, index_path=args.index)))
    index = json.loads(args.index.read_text(encoding="utf-8"))
    pairs = json.loads(args.pairs.read_text(encoding="utf-8"))
    report = analyze(args.repo, index, rows, pairs, args.archive)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2)
        print(file=file)
    print(report["counts"], report["by_role"])


if __name__ == "__main__":
    main()
