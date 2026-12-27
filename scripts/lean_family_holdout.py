"""Frozen out-of-repository test of lexical signature matching using trusted Lean 4.19.

The independent sampler reads single-line headers directly. The subject receives
only the claim and its visible spans. See docs/lean-family-holdout.md for scope.
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from codecompass_slice.lean_claims import Claim, Snapshot, check  # noqa: E402
from codecompass_slice.lean_project_check import _parse  # noqa: E402

REVISION = "6caaee842e9495688c1567e78c0e68dbb96942aa"
CHECKERS = {
    "codecompass_slice/lean_claims.py": "08f6181a7cd6ba472bdf8343ee047f0c121bf1c07cfa020d8bd371a47b50ac90",
    "codecompass_slice/lean_symbols.py": "5667f0a0115cef46d46ae6221363b44767e03a5b09939cac76ff40a13b24c16e",
}
SOURCE = {
    "List": "2c527a7b8bae9c624deda318fa2074f7713cf634fbc5dcb1f43e66a4958ed7fc",
    "Option": "7e7a9193cd5086c24cf12eb487bf2bbae5cc1f626fa1960d7531ccd97012d208",
    "Int": "1d76c5214b74ad36b5a8795a2664130c98988994657da32cf6d762e8662c4df1",
}
SEED = "lean419-lexical-holdout-v1"
COUNT = 12
_HEADER = re.compile(r"^(?:@\[[^\]]+\] +)*theorem +([A-Za-z][A-Za-z0-9_']*) +")
_FLIP = {"=": "≠", "≠": "=", "≤": "<", "<": "≤", ">": "≥", "≥": ">"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sample(source, family, count=COUNT):
    """Build gold labels without calling Lean symbol, claim or extraction code."""
    rows = []
    for number, line in enumerate(source.splitlines(), 1):
        header, split, _ = line.strip().partition(":=")
        match = _HEADER.match(header)
        if not split or not match or line.count(":=") != 1 or any(x in line for x in ('"', "/-", "--")):
            continue
        words = header.split()
        slots = [i for i, w in enumerate(words) if w in _FLIP]
        if not slots:
            continue
        name = match[1]
        truth = " ".join(words)
        index = slots[-1]
        words[index] = _FLIP[words[index]]
        order = digest(f"{SEED}/{family}/{number}/{name}".encode())
        rows.append((order, number, name, truth, " ".join(words)))
    if len(rows) < count:
        raise ValueError(f"Too few matching headers for {family}")
    return sorted(rows)[:count], len(rows)


def audit(lean, names):
    """Use only imported Init and simple qualified identifiers in a fresh directory."""
    if not names or any(not re.fullmatch(r"(List|Option|Int)\.[A-Za-z][A-Za-z0-9_']*", n) for n in names):
        raise ValueError("Invalid probe name")
    with tempfile.TemporaryDirectory() as temp:

        def execute(*args):
            return subprocess.run(
                [str(lean), *args],
                cwd=temp,
                env={"HOME": temp, "LANG": "C.UTF-8"},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=60,
                encoding="utf-8",
            )

        version = execute("--githash")
        if version.returncode or version.stdout.strip() != REVISION:
            raise ValueError("Wrong Lean revision")
        lines = ["import Init"]
        for n in names:
            lines.extend([f"#check @{n}", f"#print axioms {n}"])
        probe = Path(temp) / "CoreAudit.lean"
        probe.write_text("\n".join(lines) + "\n", encoding="utf-8")
        response = execute("--json", probe.name)
        if response.returncode:
            raise RuntimeError("Lean failed to audit the complete sample, no replacement permitted")
        rows = _parse(response.stdout, names)
        return {
            r["name"]: dict(
                signature_sha256=digest(r["signature"].encode()), axioms=r["axioms"], unexpected=r["unexpected"]
            )
            for r in rows
        }


def evaluate(source_root, selected):
    """No sample or verdict is discarded for a failed lookup or verification."""
    snapshot = Snapshot(source_root, "leanprover/lean4", REVISION)
    labels = {}
    pending = []
    results = []
    for family, rows in selected.items():
        for order, line, name, original, opposite in rows:
            key = f"lean:Init/Data/{family}/Lemmas.lean:{line}::{name}"
            row = dict(name=f"{family}.{name}", key=key, selection=order, probes=[])
            results.append(row)
            try:
                span = snapshot.read(key).span
                row.update(source_id=span.id, start=span.start, end=span.end, sha256=span.sha256)
            except (OSError, ValueError):
                span = None
                row.update(source_id="0" * 64, error="span_unavailable")
            for variant, (expected, field, shown) in enumerate(
                [
                    ("supported", original, True),
                    ("contradicted", opposite, True),
                    ("insufficient_evidence", original, False),
                ]
            ):
                uid = digest(f"{order}/{variant}".encode())
                labels[uid] = expected
                probe = Claim("literal", "signature", field, row["source_id"])
                visible = {span.id: span} if span and shown else {}
                pending.append((uid, probe, visible, row))
    for uid, probe, visible, row in sorted(pending, key=lambda t: t[0]):
        try:
            verdict = check(snapshot, [probe], visible)["literal"]["verdict"]
        except (ValueError, OSError):
            verdict = "error"
        row["probes"].append(dict(id=uid, expected_sha256=digest(probe.expected.encode()), observed=verdict))
    for row in results:
        for record in row["probes"]:
            record["gold"] = labels[record["id"]]
    return results


def metrics(rows):
    by_class = {}
    for row in rows:
        for result in row["probes"]:
            by_class.setdefault(result["gold"], Counter())[result["observed"]] += 1
    n = sum(sum(v.values()) for v in by_class.values())
    correct = sum(v[k] for k, v in by_class.items())
    return dict(n=n, correct=correct, errors=n - correct, matrix=by_class)


def run(prefix):
    prefix = prefix.resolve(strict=True)
    for path, sha in CHECKERS.items():
        if digest((ROOT / path).read_bytes()) != sha:
            raise ValueError(f"Checker changed since holdout design: {path}")
    source_root = prefix / "src/lean"
    selected = {}
    available = {}
    for family, sha in SOURCE.items():
        raw = (source_root / f"Init/Data/{family}/Lemmas.lean").read_bytes()
        if digest(raw) != sha:
            raise ValueError(f"Source differs for {family}")
        selected[family], available[family] = sample(raw.decode("utf-8"), family)
    rows = evaluate(source_root, selected)
    names = [r["name"] for r in rows]
    imported = audit(prefix / "bin/lean", names)
    for row in rows:
        row["imported"] = imported[row["name"]]
    return dict(
        schema="codecompass.lexical_holdout.v1",
        revision=REVISION,
        seed=SEED,
        source_sha256=SOURCE,
        frozen_sha256=CHECKERS,
        eligible=available,
        selected_per_family=COUNT,
        scope="lexical_signature_only",
        answer_verified=False,
        proof_replayed=False,
        source_build_equivalence_verified=False,
        imported_names=len(imported),
        with_unexpected_axioms=sum(bool(r["unexpected"]) for r in imported.values()),
        aggregate=metrics(rows),
        by_family={f: metrics([r for r in rows if r["name"].startswith(f + ".")]) for f in SOURCE},
        cases=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-prefix", required=True, type=Path, help="Trusted Lean installation, runs bin/lean")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.trusted_prefix)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
        print(file=file)
    print(result["aggregate"], result["imported_names"], result["with_unexpected_axioms"])


if __name__ == "__main__":
    main()
