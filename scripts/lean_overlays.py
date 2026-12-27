"""Reproduce, validate or serve the two pinned experimental Lean key-overlay bundles."""

import argparse
import hashlib
import io
import json
import math
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.lean_domain_lora import TARGET, WINDOWS, batches  # noqa: E402
from scripts.lean_domains import DOMAINS  # noqa: E402
from scripts.lean_role_server import command  # noqa: E402

ZIP_HASH = {
    "qwen": "6cf5e717c98ca84eac17b9e9fc2482da35681ae26318dbba1093b952ec1da455",
    "dory": "1b052e1c37c9233263e716df20d2e75e16d811f2302ce893f8864e3496c69ec2",
}
ARCH = {"qwen": "qwen3", "dory": "dory2"}
BASE = {
    "qwen": "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897",
    "dory": "432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d",
}
MANIFEST = {
    "qwen": "0197db6f337e8cea0a33604a7b731d8cdffb31c38a3c6c472deaf4af2dfa0569",
    "dory": "7bda8555f9e1ac6c720f5b2c652e0fa42879f3e0ff35da811324b2e862b5e903",
}
CORPUS = "130d7f87d3abf3e8c6cd0bb128384255fa5196815c62b623ed4cb9449f4da3cd"
NOTICES = {
    "LICENSE": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "NOTICE": "146f6416635b279d0d75ca9c74d54d43b7d96aa296a6c803463294e5d7868a67",
    "ATTRIBUTION.md": "b868d40ecd99041a4c9daf6585e3bcebae6e76d809ddf3c0b33b3409569f9519",
}
OPENMDW = "2ab44b68365473c112f5092211a38f231cb23e50de68b75a13369adbd76a74df"
ROLES = ("planner", "creator", "critic", "verifier", "finalizer")
ORIGIN = {
    "qwen": "Qwen/Qwen3-1.7B Q4_K_M, Qwen Team, Apache-2.0 (see LICENSE). Tested runner llama.cpp b13727.",
    "dory": (
        "NVIDIA Nemotron Labs Dory2.0 4B, NVIDIA, OpenMDW-1.1. DMix Q4_K_M from "
        "Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF revision f63c59bb64da9bc27dfa323496fd144d0b17c906. "
        "Tested runner shan18/llama.cpp c7a2009584dce855eb7dece379010e89f1ceb521."
    ),
}


def origin(model):
    return (
        "Experimental CodeCompass first-layer key adapters, rank 4. No base model or Lean text included.\n"
        "New overlays fitted by projected neighbor-key regression on frozen lexical features. "
        "The original models and source files were not edited. No proof verification or causal LM fine-tuning.\n"
        "Corpus: lsernau/grh-lean/grh-compact, revision 72fead102f663d5c7a407964a13dc0cf9d977207. "
        "See NOTICE, ATTRIBUTION.md and LICENSE for corpus attribution and terms.\n"
        + ORIGIN[model]
        + "\nBase SHA-256: "
        + BASE[model]
        + "\n"
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError("unapproved file type or size")
    return path.read_bytes()


def validate_tensor(blob, model, stem):
    """Match the exact GGUF v3 schema from lean_domain_lora.write, including dimensions and offsets."""

    def string(text):
        return struct.pack("<Q", len(text)) + text.encode("ascii")

    header = struct.pack("<4sIQQ", b"GGUF", 3, 2, 5)
    fields = [
        ("general.architecture", ARCH[model]),
        ("general.type", "adapter"),
        ("adapter.type", "lora"),
        ("adapter.lora.alpha", 4.0),
        ("general.name", "Lean " + stem),
    ]
    for key, value in fields:
        header += string(key) + (
            struct.pack("<I", 8) + string(value) if isinstance(value, str) else struct.pack("<If", 6, value)
        )
    dim, out = (2048, 1024) if model == "qwen" else (3072, 1536)
    header += string(TARGET + ".lora_a") + struct.pack("<IQQIQ", 2, dim, 4, 1, 0)
    header += string(TARGET + ".lora_b") + struct.pack("<IQQIQ", 2, 4, out, 1, 8 * dim)
    header += bytes(-len(header) % 32)
    if not blob.startswith(header) or len(blob) != len(header) + 8 * (dim + out):
        raise ValueError("incompatible GGUF tensor layout")
    cursor = len(header)
    for width in (dim, out):
        nonzero = False
        for (v,) in struct.iter_unpack("<e", blob[cursor : cursor + 8 * width]):
            if not math.isfinite(v):
                raise ValueError("nonfinite coefficient")
            nonzero |= v != 0
        if not nonzero:
            raise ValueError("empty tensor")
        cursor += 8 * width


def check_entries(data, model):
    report = json.loads(data["manifest.json"])
    domains = report["domains"]
    if (
        report["arch"] != ARCH[model]
        or report["base_sha256"] != BASE[model]
        or report["corpus_sha256"] != CORPUS
        or set(domains) != {*DOMAINS, "all"}
        or report["target"] != TARGET
        or report["rank"] != 4
        or sha(data["manifest.json"]) != MANIFEST[model]
    ):
        raise ValueError("manifest mismatch")
    paths = domains["all"][0]["new_files"]
    if paths != sorted(set(paths)) or len(paths) != report["files"] or len(paths) != 794:
        raise ValueError("source coverage")
    expected = set()
    covered = set()
    total = 0
    for group, parts in [*batches(paths), ("all", (list(range(len(paths))),))]:
        for step, (part, row) in enumerate(zip(parts, domains[group], strict=True), 1):
            if row["new_files"] != [paths[i] for i in part] or row["step"] != step or set(row["roles"]) != set(ROLES):
                raise ValueError("partition mismatch")
            if group != "all":
                if covered.intersection(part):
                    raise ValueError("repeated source")
                covered.update(part)
                total += row["new_tokens"]
            for role, meta in row["roles"].items():
                stem = f"{group}-{step}-{role}"
                name = stem + ".gguf"
                expected.add(name)
                blob = data[name]
                if (
                    meta["file"] != name
                    or len(blob) != meta["bytes"]
                    or sha(blob) != meta["sha256"]
                    or tuple(meta["offsets"]) != WINDOWS[role]
                ):
                    raise ValueError("adapter mismatch")
                validate_tensor(blob, model, stem)
    if (
        len(covered) != 794
        or total != report["tokens"]
        or total != domains["all"][0]["new_tokens"]
        or len(expected) != 85
    ):
        raise ValueError("incomplete coverage")
    notices = dict(NOTICES)
    if model == "dory":
        notices["LICENSE.OpenMDW-1.1"] = OPENMDW
    if (
        any(sha(data[name]) != value for name, value in notices.items())
        or data["ORIGIN.txt"] != origin(model)
        or set(data) != expected | set(notices) | {"manifest.json", "ORIGIN.txt"}
    ):
        raise ValueError("missing notices or unexpected member")
    return report


def package(source, root, model, openmdw=None):
    files = {p.name: read(p, 180000) for p in source.iterdir()}
    files.update({k: read(root / k, 40000) for k in NOTICES})
    if model == "dory":
        if openmdw is None:
            raise ValueError("OpenMDW license required")
        files["LICENSE.OpenMDW-1.1"] = read(openmdw, 4000)
    files["ORIGIN.txt"] = origin(model)
    check_entries(files, model)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, value in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, value)
    return buffer.getvalue()


def load(path, model):
    raw = read(path, 4_000_000)
    if sha(raw) != ZIP_HASH[model]:
        raise ValueError("bundle hash mismatch")
    files = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for item in archive.infolist():
            name = item.filename
            if (
                name != item.orig_filename
                or name in files
                or "/" in name
                or "\\" in name
                or ":" in name
                or name in {"", ".", ".."}
                or not stat.S_ISREG(item.external_attr >> 16)
                or item.compress_type != zipfile.ZIP_STORED
                or item.file_size > 180000
                or len(files) >= 91
            ):
                raise ValueError("unsafe archive entry")
            files[name] = archive.read(item)
    return files, check_entries(files, model)


def check_base(path, model):
    base = path.resolve(strict=True)
    if not base.is_file():
        raise ValueError("expected local GGUF")
    with base.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != BASE[model]:
            raise ValueError("wrong GGUF base")
    return base


def routes(model, port):
    if model not in ARCH or not 1 <= port <= 65535:
        raise ValueError("invalid endpoint")
    return {
        role: dict(server=f"http://127.0.0.1:{port}", model=model, template=ARCH[model], lora=i)
        for i, role in enumerate(ROLES)
    }


def stage(files, directory, group, step):
    if group not in (*DOMAINS, "all") or step not in (1, 2) or (group == "all" and step != 1):
        raise ValueError("unknown checkpoint")
    if any(c in str(directory) for c in ",:"):
        raise ValueError("llama.cpp adapter path separator")
    paths = []
    for role in ROLES:
        path = directory / (role + ".gguf")
        with path.open("xb") as f:
            f.write(files[f"{group}-{step}-{role}.gguf"])
        paths.append(str(path) + ":0")
    return ["--lora-init-without-apply", "--lora-scaled", ",".join(paths)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=ARCH)
    parser.add_argument("action", choices=("verify", "pack", "routes", "serve"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--domain", choices=("all", *DOMAINS), default="all")
    parser.add_argument("--step", type=int, choices=(1, 2), default=1)
    parser.add_argument("--port", type=int, default=19311)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--licenses", type=Path)
    parser.add_argument("--openmdw", type=Path)
    args = parser.parse_args()
    model = args.model
    archive = args.archive or ROOT / "docs" / f"lean-{model}-overlays.zip"
    if args.action == "pack":
        if not (args.archive and args.input and args.licenses):
            parser.error("provide a new --archive, --input and --licenses")
        raw = package(args.input, args.licenses, model, args.openmdw)
        if sha(raw) != ZIP_HASH[model]:
            raise ValueError("nonreproducible archive")
        with archive.open("xb") as f:
            f.write(raw)
        return
    files, report = load(archive, model)
    if args.action == "routes":
        print(json.dumps(routes(model, args.port), indent=2))
        return
    if args.action == "verify":
        if args.base:
            check_base(args.base, model)
        print(
            json.dumps(
                dict(
                    model=model,
                    adapters=85,
                    files=report["files"],
                    tokens=report["tokens"],
                    zip_sha256=ZIP_HASH[model],
                    base_verified=bool(args.base),
                )
            )
        )
        return
    if not args.binary or not args.base:
        parser.error("provide --base and --binary")
    base = check_base(args.base, model)
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        slot_dir = directory / "slots"
        slot_dir.mkdir(mode=0o700)
        argv = command(
            str(args.binary.resolve(strict=True)),
            str(base),
            args.port,
            str(slot_dir),
            alias=model,
            dory2=model == "dory",
            ctx_per_slot=2048 if model == "dory" else 3072,
        )
        subprocess.run(argv + stage(files, directory, args.domain, args.step), check=True)


if __name__ == "__main__":
    main()
