"""Generate supervised source-match controls and compare paired verifier votes."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_role_traces import fingerprint
from scripts.lean_blind_controls import JUDGES, LABELS, metrics, prepare


def generated(seed, size):
    """Labels follow directly from literal equality. No model or reviewer verdict used."""
    if type(size) is not int or not 1 <= size <= 10000:
        raise ValueError("Invalid fixture size")
    cases = []
    for i in range(size):
        k = int(fingerprint([seed, i])[:8], 16) % 10007
        symbol = f"Example{seed}_{i}"
        pairs = [
            (f"{symbol}.bound {k}", f"{symbol}.bound {k + 1}"),
            (f"(n : Nat) : n ≤ n + {k}", f"(n : Nat) : n < n + {k}"),
            (f"∀ i, {symbol} i → i ≠ {k}", f"∀ i, {symbol} i → i = {k}"),
            (f"x ^ {k} = {symbol} y", f"x ^ {k + 1} = {symbol} y"),
        ]
        good, bad = pairs[i % len(pairs)]
        cases.append(
            dict(
                i=i,
                levels=dict(literal=good),
                controls=[dict(gold=LABELS[v], expected=t) for v, t in (("0", bad), ("1", good), ("2", good))],
            )
        )
    return dict(scope="lexical_source_only", cases=cases)


def write_dataset(dest, size=16):
    manifest = dict(schema="codecompass.role_sft.v1", scope="synthetic_literal_comparison_only", files={})
    dest.mkdir(mode=0o700)
    for role in JUDGES:
        (dest / role).mkdir(mode=0o700)
    seen = set()
    for split, seed, n in (("train", 17, size), ("validation", 42, max(4, size // 4))):
        rows = prepare(generated(seed, n), seed)
        for role in JUDGES:
            rel = f"{role}/{split}.jsonl"
            buf = []
            for _, who, gold, prompt in rows:
                if who != role:
                    continue
                key = fingerprint(prompt)
                if key in seen:
                    raise ValueError("Repeated prompt")
                seen.add(key)
                messages = prompt + [dict(role="assistant", content=gold)]
                buf.append(json.dumps(dict(messages=messages), ensure_ascii=False) + "\n")
            raw = "".join(buf).encode()
            (dest / rel).write_bytes(raw)
            manifest["files"][rel] = dict(rows=len(buf), sha256=hashlib.sha256(raw).hexdigest())
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def paired(before, after):
    """A correct abstention on missing evidence is distinct from a rejected truth."""

    def index(r):
        out = {}
        for c in r["calls"]:
            key = (c["i"], c["role"], c["prompt_sha256"])
            if key in out or c["gold"] not in LABELS or c["vote"] not in LABELS or c["role"] not in JUDGES:
                raise ValueError("Invalid control")
            out[key] = c
        return out

    for field in ("scope", "revision", "model", "temperature", "labels"):
        if before[field] != after[field]:
            raise ValueError("Conditions changed: " + field)
    a, b = index(before), index(after)
    if a.keys() != b.keys() or not a or any(a[k]["gold"] != b[k]["gold"] for k in a):
        raise ValueError("Unpaired cases")
    result = {}
    for role in JUDGES:
        keys = [k for k in a if k[1] == role]
        if not keys:
            continue
        if {a[k]["gold"] for k in keys} != set(LABELS):
            raise ValueError("Missing contrast class")
        left, right = [metrics([arm[k] for k in keys]) for arm in (a, b)]

        def errors(m):
            return dict(
                false_negative=m["true_rejected"],
                false_positive=m["false_accepted"],
                unsupported_release=m["missing_accepted"],
            )

        old, new = errors(left), errors(right)
        result[role] = dict(
            before=left,
            after=right,
            delta={k: new[k] - v for k, v in old.items()},
            fixed=sum(a[k]["vote"] != a[k]["gold"] == b[k]["vote"] for k in keys),
            introduced=sum(a[k]["vote"] == a[k]["gold"] != b[k]["vote"] for k in keys),
            fewer_false_negatives_without_tradeoff=new["false_negative"] < old["false_negative"]
            and all(new[k] <= old[k] for k in old)
            and right["correct_abstentions"] >= left["correct_abstentions"],
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    data = sub.add_parser("dataset")
    data.add_argument("destination", type=Path)
    data.add_argument("--size", type=int, default=16)
    check = sub.add_parser("compare")
    check.add_argument("before", type=Path)
    check.add_argument("after", type=Path)
    args = p.parse_args()
    if args.action == "dataset":
        print(json.dumps(write_dataset(args.destination, args.size), indent=2))
    else:
        print(
            json.dumps(
                paired(*(json.loads(path.read_text(encoding="utf8")) for path in (args.before, args.after))), indent=2
            )
        )
