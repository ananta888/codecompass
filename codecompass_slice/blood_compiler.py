"""Run an explicitly trusted Blood toolchain against one closed, validated unit."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .blood_checks import Case, digest
from .blood_python import Translation
from .blood_symbols import BloodError


@dataclass(frozen=True, slots=True)
class Toolchain:
    compiler: Path
    sha256: str
    verify: bool


def _tests(program: Translation, cases: list[Case]) -> str:
    """Compare successful Python results by making the VM assert each concrete value."""
    rows = []
    for case in cases:
        if case["outcome"] == "returned":
            args = ", ".join(str(x).lower() for x in case["args"])
            expected = str(case["result"]).lower()
            rows.append(f"    assert {program.name}({args}) == {expected}")
    if not rows:
        raise BloodError("no returning vectors for differential test")
    return f'namespace {program.namespace}\n\ntest "codecompass differential" {{\n' + "\n".join(rows) + "\n}\n"


def _sandbox(root: Path, compiler: Path) -> list[str]:
    cmd = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--clearenv",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(root / "blood"),
        "/tool/blood",
        "--ro-bind",
        str(root / "src"),
        "/src",
        "--bind",
        str(root / "state"),
        "/state",
        "--chdir",
        "/src",
        "--setenv",
        "HOME",
        "/tmp",
        "--setenv",
        "PATH",
        "/usr/bin",
    ]
    store = compiler.parent / "std-store"
    if store.is_dir() and not store.is_symlink():
        cmd.extend(["--ro-bind", str(store), "/tool/std-store"])
    return [
        *cmd,
        "/usr/bin/prlimit",
        "--cpu=15",
        "--as=4294967296",
        "--fsize=8388608",
        "--nofile=128",
        "--",
        "/tool/blood",
        "--db",
        "/state/db",
        "--frozen",
    ]


def check(tool: Toolchain, source: bytes, translation: Translation, cases: list[Case]) -> list[dict]:
    binary = tool.compiler.read_bytes()
    if not re.fullmatch("[0-9a-f]{64}", tool.sha256) or digest(binary) != tool.sha256:
        raise BloodError("Blood compiler SHA-256 mismatch")
    receipts = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        (root / "blood").write_bytes(binary)
        (root / "blood").chmod(0o500)
        (root / "state").mkdir()
        src = root / "src"
        src.mkdir()
        (src / "spec.blood").write_bytes(source)
        manifest = f'Package {{ name: "{translation.namespace}" }}\n'.encode()
        (src / "package.blood").write_bytes(manifest)
        command = _sandbox(root, tool.compiler.resolve())

        def run(*args: str) -> bytes:
            with tempfile.TemporaryFile() as output:
                try:
                    result = subprocess.run(
                        [*command, *args],
                        cwd=root,
                        env={},
                        stdin=subprocess.DEVNULL,
                        stdout=output,
                        stderr=subprocess.DEVNULL,
                        timeout=20,
                        check=False,
                    )
                except subprocess.TimeoutExpired as exc:
                    raise BloodError(f"Blood timeout: {args}") from exc
                if result.returncode:
                    raise BloodError(f"isolated Blood command failed ({result.returncode}): {args}")
                output.seek(0)
                data = output.read(8388609)
            if len(data) > 8388608:
                raise BloodError("oversized Blood output")
            receipts.append(
                {
                    "args": ["--db", "/state/db", "--frozen", *args],
                    "exit": 0,
                    "compiler_sha256": tool.sha256,
                    "package_sha256": digest(manifest),
                    "stdout_sha256": digest(data),
                }
            )
            return data

        report = json.loads(run("--json", "check"))
        if not isinstance(report, dict) or report.get("ok") is not True:
            raise BloodError("Blood did not confirm check")
        signatures = run("--read-only-store", "map", "--sig", translation.namespace + ".*")
        definition = run("--read-only-store", "show", translation.namespace + "." + translation.name)
        if not signatures.strip() or not definition.strip():
            raise BloodError("Blood returned no definition evidence")
        if tool.verify:
            run("--read-only-store", "verify")
        if cases:
            tests = _tests(translation, cases)
            (src / "spec_tests.blood").write_text(tests, encoding="utf-8")
            run("test", "--engine", "vm", "-k", "codecompass differential")
            receipts[-1]["test_sha256"] = digest(tests.encode())
            receipts[-1]["assertions"] = sum(c["outcome"] == "returned" for c in cases)
    return receipts
