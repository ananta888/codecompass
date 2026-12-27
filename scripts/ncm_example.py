"""Run the original TinyStories generator from a trusted checkout. No modifications or downloads."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codecompass_slice.lean_ncm import LEVELS, REVISION, WEIGHTS


def example(root, python):
    root = Path(root).resolve()
    for name, digest in {
        **WEIGHTS,
        "generator.pt": "901d7fa66ab7cce036c9a2d6b15bfe6569470d235bed843338cc92bb65fccfea",
    }.items():
        with (root / "artifacts/tinystories" / name).open("rb") as src:
            if hashlib.file_digest(src, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected digest for {name}")
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "sample.jsonl"
        subprocess.run(
            [
                python,
                "generate.py",
                "--config",
                "configs/generation/tinystories.yaml",
                "--trajectory",
                "--out",
                str(path),
            ],
            check=True,
            cwd=root,
            stdout=subprocess.DEVNULL,
            timeout=300,
        )
        sample = json.loads(path.read_text())
    if (
        sample["task"] != "tinystories"
        or sample["seed"] != 7
        or not sample["output"]
        or [x["codes"] for x in sample["trajectory"]] != LEVELS
    ):
        raise ValueError("Unexpected upstream example output")
    return dict(
        task=sample["task"],
        seed=sample["seed"],
        levels=LEVELS,
        tested_revision=REVISION,
        output_sha256=hashlib.sha256(sample["output"].encode()).hexdigest(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trusted-checkout", type=Path, required=True)
    parser.add_argument("--python", default=os.getenv("CODECOMPASS_NCM_PYTHON", sys.executable))
    args = parser.parse_args()
    print(json.dumps(example(args.trusted_checkout, args.python), indent=2))
