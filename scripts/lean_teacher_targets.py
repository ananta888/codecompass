"""Rebuild or verify the pinned private German reference set. Never retrieve model answers.

This is teacher material for known development tasks, never a blind test. The
private input can be the previously exported JSONL. No private text is bundled.
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from codecompass_slice.lean_claims import Snapshot, citations  # noqa: E402
from codecompass_slice.lean_role_traces import fingerprint  # noqa: E402
from scripts.lean_distill import _unique  # noqa: E402

REVISION = "72fead102f663d5c7a407964a13dc0cf9d977207"
REPO = "lsernau/grh-lean"
REVIEWED = "f438c980f425c0d1ca0f8f1f8b33796856bb1f8c005e49a63cd45c78887add34"
SOURCES = "704c450fb12644f1d34c27c40026e902d6e71f289470778cada79c8e611d50e0"
SYSTEM = (
    "Erkläre die angegebene Lean-Schlusskette auf Deutsch. Nenne wesentliche Voraussetzungen und "
    "begründe den Übergang. Beziehe dich mit nummerierten Belegen auf die angegebenen Deklarationen."
)
FIELDS = ("i", "family", "question", "target", "ids")


def read(path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("Oversized reference input")
    return [json.loads(line, object_pairs_hook=_unique) for line in path.read_text(encoding="utf-8").splitlines()]


def example(snapshot, row):
    if not isinstance(row["ids"], list) or not 1 <= len(row["ids"]) <= 10 or len(set(row["ids"])) != len(row["ids"]):
        raise ValueError("Missing or repeated source")
    for field in ("family", "question", "target"):
        text = row[field]
        if not isinstance(text, str) or not text.strip() or len(text) > 4096 or "<|" in text or "\x00" in text:
            raise ValueError("Invalid training field")
    refs = []
    for number, key in enumerate(row["ids"], 1):
        span = snapshot.read(key).span
        if span.truncated or not snapshot.verify(span):
            raise ValueError("Invalid or truncated reference")
        path = key.split(":")[1]
        name = key.split("::")[-1]
        refs.append(
            dict(
                number=number,
                source_id=span.id,
                declaration=name,
                path=path,
                line_start=span.line_start,
                line_end=span.line_end,
                start=span.start,
                end=span.end,
                file_sha256=span.file_sha256,
                sha256=span.sha256,
            )
        )
    labels = {r["number"]: r["source_id"] for r in refs}
    if set(citations(row["target"], labels)) != set(labels.values()):
        raise ValueError("Reference must cite all listed declarations")
    index = "\n".join(f"[{r['number']}] {r['declaration']}" for r in refs)
    messages = [
        dict(role="system", content=SYSTEM),
        dict(role="user", content=row["question"] + "\n\n" + index),
        dict(role="assistant", content=row["target"]),
    ]
    result = dict(
        schema="codecompass.lean_teacher.v1",
        **row,
        task=fingerprint(row["question"].strip().casefold()),
        repository=snapshot.repository,
        revision=snapshot.revision,
        role="creator",
        declarations=[r["declaration"] for r in refs],
        sources=refs,
        messages=messages,
        reviewed_by="ai_source_review",
        answer_verified=False,
        split="train",
        evaluation_allowed=False,
        leakage_group="grh-compact-development-12",
        scope="source_checked_explanation",
        caveat="KI-Referenz anhand des Quelltexts. Keine Kernelprüfung der deutschen Erklärung.",
    )
    return dict(result, id=fingerprint(result))


def build(root, rows):
    # Pin only the fields needed to regenerate records. Do not copy extraneous input fields.
    base = [{k: row[k] for k in FIELDS} for row in rows]
    if len(base) != 12 or fingerprint(base) != REVIEWED:
        raise ValueError("Unreviewed or modified source questions, targets or declaration map")
    snapshot = Snapshot(root, REPO, REVISION)
    result = [example(snapshot, row) for row in base]
    if fingerprint([[r["source_id"] for r in record["sources"]] for record in result]) != SOURCES:
        raise ValueError("The reviewed Lean sources have changed")
    return result


def export(path, rows):
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    with open(path, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as stream:
        stream.write(data)
    if read(path) != rows:
        raise ValueError("Failed export round trip")
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src-root", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    raw = read(args.input)
    result = build(args.src_root, raw)
    if args.verify:
        if result != raw:
            raise ValueError("Reference dataset differs from regenerated records")
        digest = hashlib.sha256(args.input.read_bytes()).hexdigest()
    else:
        dest = args.output.resolve()
        if dest.is_relative_to(args.src_root.resolve()) or dest.is_relative_to(ROOT):
            parser.error("Use a private destination outside the source and CodeCompass trees")
        digest = export(args.output, result)
    print(json.dumps(dict(rows=len(result), links=sum(len(r["sources"]) for r in result), sha256=digest)))


if __name__ == "__main__":
    main()
