"""Dedicated loopback runner for the optional Dory route of the project viewer."""

import argparse
import hashlib
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_overlays import load  # noqa: E402
from scripts.lean_role_server import command  # noqa: E402

SHA = "432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", default="llama-server")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--loops", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    with args.model.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            parser.error("Dory GGUF differs from the training model")
    with tempfile.TemporaryDirectory() as path:
        cmd = command(
            args.binary,
            str(args.model),
            18756,
            path,
            dory2=True,
            cpu=args.cpu,
            ctx_per_slot=1024,
            loops=args.loops,
            alias="codecompass-dory",
        )
        files, _ = load(Path(__file__).resolve().parents[1] / "docs/lean-dory-overlays.zip", "dory")
        if args.adapter:
            if args.adapter.stat().st_size > 16000000:
                parser.error("Invalid adapter size")
            files["lessons.gguf"] = args.adapter.read_bytes()
            if SHA.encode() not in files["lessons.gguf"][:1024]:
                parser.error("Adapter must match the Dory base")
        paths = []
        for name, raw in sorted(files.items()):
            if name.endswith(".gguf"):
                target = Path(path) / name
                target.write_bytes(raw)
                paths.append(str(target))
        token = secrets.token_urlsafe(24)
        secret = Path(path) / "key"
        secret.write_text(token)
        cmd.extend(["--lora", ",".join(paths), "--lora-init-without-apply", "--api-key-file", str(secret)])
        print("Lokaler Sitzungsschlüssel", token, flush=True)
        return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
