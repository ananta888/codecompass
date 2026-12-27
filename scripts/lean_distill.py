"""Export reviewed role traces to private SFT chat JSONL files, entirely offline.

Input reviews are JSON lines with id, reviewer and decision (approve, correct or
reject). Only correct requires a replacement target. A task's SHA-256 modulo 10
assigns all its roles and rounds to validation (0) or train (1–9).
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_slots import ROLES

_HEX = re.compile("[0-9a-f]{64}")
_CONTROL = re.compile(r"<\||[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]")
_MAX_LINE = 128 * 1024


def _encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON field")
    return result


def _lines(path, metadata):
    digest = hashlib.sha256()
    count = 0
    with Path(path).open("rb") as stream:
        while raw := stream.readline(_MAX_LINE + 1):
            count += 1
            if len(raw) > _MAX_LINE:
                raise ValueError("Record exceeds 128 KiB")
            digest.update(raw)
            row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
            if not isinstance(row, dict) or not _HEX.fullmatch(_text(row.get("id"), 64)):
                raise ValueError(f"Invalid record ID on line {count}")
            yield row
    metadata.update(rows=count, sha256=digest.hexdigest())


def _text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or _CONTROL.search(value):
        raise ValueError("Invalid text, length or control token")
    return value


def _reviews(path, metadata):
    result = {}
    for review in _lines(path, metadata):
        decision = review.get("decision")
        keys = {"id", "reviewer", "decision"}
        if decision == "correct":
            keys.add("target")
            _text(review.get("target"), 8192)
        if decision not in ("approve", "correct", "reject") or review.keys() != keys:
            raise ValueError("Invalid review")
        _text(review["reviewer"], 256)
        if review["id"] in result:
            raise ValueError("Duplicate review")
        result[review["id"]] = review
    return result


def _validate(row):
    if row.get("schema") != "codecompass.role_trace.v1" or row.get("status") != "unreviewed":
        raise ValueError("Unknown schema or status")
    if row.get("role") not in ROLES or not _HEX.fullmatch(_text(row.get("task"), 64)):
        raise ValueError("Invalid role or task")
    if type(row.get("round")) is not int or not 0 <= row["round"] <= 32:
        raise ValueError("Invalid round")
    _text(row.get("run_id"), 256)
    _text(row.get("stage"), 64)
    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) != 2:
        raise ValueError("Expected system and user messages")
    for item, name in zip(messages, ("system", "user"), strict=True):
        if not isinstance(item, dict) or item.keys() != {"role", "content"} or item["role"] != name:
            raise ValueError("Invalid message role or fields")
        _text(item["content"], 32768)
    _text(row.get("output"), 8192)
    choices = row.get("choices")
    if choices is not None and (
        not isinstance(choices, list)
        or not 1 <= len(choices) <= 10
        or any(_text(c, 1) not in "0123456789" for c in choices)
        or len(set(choices)) != len(choices)
        or row["output"] not in choices
    ):
        raise ValueError("Invalid constrained answer")
    payload = {k: v for k, v in row.items() if k != "id"}
    if hashlib.sha256(_encode(payload)).hexdigest() != row["id"]:
        raise ValueError("Trace ID does not match contents")


def distill(traces, reviews, output):
    """Validate all records before creating a new output directory."""
    root = Path(output)
    if root.exists() or root.is_symlink():
        raise FileExistsError(root)
    manifest = dict(
        schema="codecompass.role_sft.v1",
        traces={},
        reviews={},
        files={},
        split="int(task,16)%10 == 0 for validation",
        duplicates=0,
    )
    pending = _reviews(reviews, manifest["reviews"])
    examples = {}
    seen = set()
    for row in _lines(traces, manifest["traces"]):
        _validate(row)
        key = row["id"]
        if key in seen:
            manifest["duplicates"] += 1
            continue
        seen.add(key)
        review = pending.pop(key, None)
        if not review or review["decision"] == "reject":
            continue
        target = review.get("target", row["output"])
        if row.get("choices") is not None and target not in row["choices"]:
            raise ValueError("Correction outside the allowed choices")
        prompt = hashlib.sha256(_encode([row["role"], row["messages"]])).hexdigest()
        split = "validation" if int(row["task"], 16) % 10 == 0 else "train"
        example = _encode(dict(messages=[*row["messages"], dict(role="assistant", content=target)])) + b"\n"
        entry = (row["role"], split, example)
        if prompt in examples:
            if examples[prompt] != entry:
                raise ValueError("Conflicting targets or split leakage for an identical prompt")
            manifest["duplicates"] += 1
        examples[prompt] = entry
    if pending:
        raise ValueError("Unknown review ID")
    root.mkdir(mode=0o700)
    for role in ROLES:
        (root / role).mkdir(mode=0o700)
        for split in ("train", "validation"):
            name = f"{role}/{split}.jsonl"
            digest = hashlib.sha256()
            count = 0
            with (root / name).open("xb") as stream:
                for r, s, data in examples.values():
                    if (r, s) == (role, split):
                        stream.write(data)
                        digest.update(data)
                        count += 1
            manifest["files"][name] = dict(rows=count, sha256=digest.hexdigest())
    manifest["examples"] = len(examples)
    with (root / "manifest.json").open("xb") as stream:
        stream.write(_encode(manifest) + b"\n")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("traces", "reviews", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(distill(args.traces, args.reviews, args.output)))
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
