"""Run an explicitly trusted Blood toolchain against one closed, validated unit."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .blood_checks import Case, digest
from .blood_native import BINARY, LLVM, harness, validate_tools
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


def _sandbox(root: Path, compiler: Path, *, native: bool = False) -> list[str]:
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
    if native:
        cmd.extend(["--ro-bind", str(compiler.parent / LLVM), "/llvm", "--setenv", "PATH", "/llvm/bin:/usr/bin"])
    return [
        *cmd,
        "/usr/bin/prlimit",
        "--cpu=15",
        "--as=4294967296",
        "--fsize=67108864" if native else "--fsize=8388608",
        "--nofile=128",
        "--",
        "/tool/blood",
        "--db",
        "/state/db",
        "--frozen",
    ]


def check(tool: Toolchain, source: bytes, translation: Translation, cases: list[Case]) -> list[dict]:
    receipts, _ = _check(tool, source, translation, cases)
    return receipts


def check_native(
    tools: Path, source: bytes, translation: Translation, vectors: list[tuple[int, ...]]
) -> tuple[list[dict], dict[str, bytes]]:
    root = tools.resolve()
    validate_tools(root)
    tests = harness(translation, vectors)
    return _check(Toolchain(root / "blood", BINARY, False), source, translation, [], native_tests=tests)


def _check(
    tool: Toolchain, source: bytes, translation: Translation, cases: list[Case], *, native_tests: bytes | None = None
) -> tuple[list[dict], dict[str, bytes]]:
    native = native_tests is not None
    binary = tool.compiler.read_bytes()
    if not re.fullmatch("[0-9a-f]{64}", tool.sha256) or digest(binary) != tool.sha256:
        raise BloodError("Blood compiler SHA-256 mismatch")
    receipts = []
    evidence = {}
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
        command = _sandbox(root, tool.compiler.resolve(), native=native)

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

        checked = run("--json", "check")
        report = json.loads(checked)
        if not isinstance(report, dict) or report.get("ok") is not True:
            raise BloodError("Blood did not confirm check")
        signatures = run("--read-only-store", "map", "--sig", translation.namespace + ".*")
        definition = run("--read-only-store", "show", translation.namespace + "." + translation.name)
        if not signatures.strip() or not definition.strip():
            raise BloodError("Blood returned no definition evidence")
        if tool.verify:
            run("--read-only-store", "verify")
        if native_tests is not None:
            symbol = translation.namespace + "." + translation.name
            if (
                report.get("stage") != "check"
                or report.get("defs") != 1
                or f"fn {symbol}(".encode() not in signatures
                or not signatures.startswith(b"spec.blood:\n")
                or f"| namespace {translation.namespace};".encode() not in definition
                or f"| fn {translation.name}(".encode() not in definition
            ):
                raise BloodError("missing native definition evidence")
            (src / "spec_tests.blood").write_bytes(native_tests)
            output = run("--json", "test", "--offline", "--engine", "native", "--show-output")
            receipts[-1]["test_sha256"] = digest(native_tests)
            evidence = {
                "check.json": checked,
                "map.txt": signatures,
                "show.txt": definition,
                "spec_tests.blood": native_tests,
                "native.json": output,
                "package.blood": manifest,
            }
        elif cases:
            tests = _tests(translation, cases)
            (src / "spec_tests.blood").write_text(tests, encoding="utf-8")
            run("test", "--engine", "vm", "-k", "codecompass differential")
            receipts[-1]["test_sha256"] = digest(tests.encode())
            receipts[-1]["assertions"] = sum(c["outcome"] == "returned" for c in cases)
    return receipts, evidence
