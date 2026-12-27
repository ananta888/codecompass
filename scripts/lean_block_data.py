"""Private, provenance-bound declaration spelling controls with unseen file groups."""

import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_symbols import parse_lean_module
from scripts.lean_domains import domain

SPLITS = {
    "train1": ("analytic", 16),
    "train2": ("arithmetic", 16),
    "validation": ("algebra", 4),
    "test": ("geometry", 12),
}


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def examples(root):
    seen = set()
    files = sorted(root.rglob("*.lean"), key=lambda f: digest(f.relative_to(root).as_posix()))
    for tag, (group, count) in SPLITS.items():
        rows = []
        for file in files:
            path = file.relative_to(root).as_posix()
            if domain(path) != group:
                continue
            text = file.read_text(encoding="utf-8")
            symbols = parse_lean_module(path, text).symbols
            for s in symbols:
                if s.kind not in ("theorem", "lemma", "def") or not 8 <= len(s.name) <= 48 or s.name.casefold() in seen:
                    continue
                line = text.splitlines()[s.line - 1].strip()
                if not 18 <= len(line) <= 92 or s.name not in line or "--" in line or "/-" in line:
                    continue
                index = line.index(s.name) + len(s.name) - 1
                fake = line[:index] + ("a" if line[index] != "a" else "b") + line[index + 1 :]
                if fake in text:
                    continue
                seen.add(s.name.casefold())
                for label, source, proposal in [(1, line, line), (0, line, fake), (2, None, line)]:
                    rows.append(
                        dict(
                            id=digest(f"{path}:{s.line}:{label}:{line}"),
                            domain=group,
                            file=path,
                            line=s.line,
                            name=s.name,
                            source=source,
                            proposal=proposal,
                            label=label,
                            file_sha256=digest(text),
                        )
                    )
                break
            if len(rows) == 3 * count:
                break
        if len(rows) != 3 * count:
            raise ValueError("Insufficient independent files in " + group)
        random.Random(42).shuffle(rows)
        yield tag, rows


if __name__ == "__main__":
    root, dest = map(Path, sys.argv[1:])
    data = dict(examples(root))
    dest.mkdir(mode=0o700)
    for tag, rows in data.items():
        payload = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
        (dest / (tag + ".jsonl")).write_text(payload, encoding="utf-8")
        print(tag, len(rows), digest(payload))
