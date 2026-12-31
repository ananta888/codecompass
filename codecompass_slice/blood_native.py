"""Pinned Blood v0.0.28 native observations for finite, total i64 grids."""

from __future__ import annotations

import hashlib
import itertools
import re
from pathlib import Path

from .blood_python import MAX, MIN, Translation
from .blood_symbols import BloodError

# Packaged pins. The operator's checkout and its manifest are never trusted for these.
VERSION = "0.0.28"
BINARY = "988ce52183d0709b86602a9cc49d8a83282b25a636c196c384806868568cba10"
LICENSE = "b1fe69afe2f6fe0884efc8936dab69bbdf3a319b3828a965ee1304fbd6a60021"
STORE = "013a00a63c185a10e96d2c4bafc10433eabd52631d4e5a95cc9354a2bb3adc6b"
LLVM = "clang/usr/lib/llvm-18"
CLANG = "4158ba47598824ebe58f2cc44cdfea81e0c88da149ec1680cc1f6407b2513ea6"
ROW = 16


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _tree(root: Path, folder: str) -> str:
    tree = root / folder
    if tree.resolve() != tree or not tree.is_dir():
        raise BloodError("missing or linked native tool directory")
    index = hashlib.sha256()
    for path in sorted(tree.rglob("*"), key=lambda p: p.as_posix()):
        if path.is_symlink():
            aliases = {tree / "bin" / name for name in ("clang++", "clang-18", "clang-cpp")}
            if folder != LLVM or path not in aliases or path.readlink() != Path("clang"):
                raise BloodError("unexpected toolchain symlink")
        elif path.is_file():
            index.update(f"{_sha(path)}  {path.relative_to(root)}\n".encode())
        elif not path.is_dir():
            raise BloodError("unexpected toolchain entry")
    return index.hexdigest()


def validate_tools(root: Path) -> None:
    if (
        any((root / p).is_symlink() or not (root / p).is_file() for p in ("blood", "LICENSE"))
        or _sha(root / "LICENSE") != LICENSE
        or _tree(root, "std-store") != STORE
        or _tree(root, LLVM) != CLANG
    ):
        raise BloodError("unexpected native toolchain, license, store or Clang digest")
    # The compiler adapter checks the binary digest on the actual bytes it stages.


def grid(program: Translation, domain: str) -> list[tuple[int, ...]]:
    if program.result_type != "i64" or set(program.parameters) != {"i64"}:
        raise BloodError("bounded mode requires i64 arguments and result")
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,18})\.\.(?:0|[1-9][0-9]{0,18})", domain):
        raise BloodError("expected an inclusive nonnegative i64 domain like 0..15")
    low, high = map(int, domain.split(".."))
    if high > MAX or low > high or (high - low + 1) ** len(program.parameters) > 256:
        raise BloodError("expected 1..256 Cartesian cases within i64")
    return list(itertools.product(range(low, high + 1), repeat=len(program.parameters)))


def harness(program: Translation, vectors: list[tuple[int, ...]]) -> bytes:
    """Inputs only. No expected values, contracts or arithmetic copied from Python."""
    lines = [f"namespace {program.namespace}"]
    for start in range(0, len(vectors), ROW):
        lines.append(f'test "row_{start // ROW}" {{')
        for args in vectors[start : start + ROW]:
            lines.append(f"    let _ = dbg({program.name}({', '.join(map(str, args))}))")
        lines.append("}")
    return ("\n".join(lines) + "\n").encode()


def observations(report: dict, namespace: str, count: int) -> list[int]:
    rows = (count + ROW - 1) // ROW
    expected = dict.fromkeys(("picked", "executed", "passed"), rows)
    expected.update(dict.fromkeys(("cached", "failed", "skipped", "refused", "omitted", "exit_code"), 0))
    if (
        not 1 <= count <= 256
        or not isinstance(report, dict)
        or report.get("ok") is not True
        or report.get("requested_engine") != "native"
        or any(type(report.get(k)) is not int or report[k] != n for k, n in expected.items())
        or report.get("refusals") != []
        or report.get("exclusions") != []
        or not isinstance(report.get("choices"), list)
        or len(report["choices"]) != rows
    ):
        raise BloodError("incomplete native run")
    values = []
    for row in range(rows):
        name = f"{namespace}.row_{row}"
        matches = [c for c in report["choices"] if isinstance(c, dict) and c.get("name") == name]
        if len(matches) != 1:
            raise BloodError("missing or duplicate native row")
        choice = matches[0]
        obs = choice.get("observation")
        if (
            choice.get("path") != "spec_tests.blood"
            or choice.get("engine") != "native"
            or choice.get("cached") is not False
            or not isinstance(obs, dict)
            or obs.get("engine") != "native"
            or type(obs.get("ran")) is not int
            or obs.get("ran") != 1
            or obs.get("stop") != "Complete"
            or obs.get("budget_reached") is not False
            or obs.get("stdout") != ""
            or not isinstance(obs.get("stderr"), str)
        ):
            raise BloodError("incomplete native observation")
        lines = obs["stderr"].splitlines()
        if len(lines) != min(ROW, count - row * ROW):
            raise BloodError("incomplete native output")
        for offset, line in enumerate(lines):
            number = 3 + row * (ROW + 2) + offset
            match = re.fullmatch(rf"spec_tests\.blood:{number}: (-?[0-9]{{1,19}})", line)
            if not match or not MIN <= int(match[1]) <= MAX:
                raise BloodError("invalid native value or source position")
            values.append(int(match[1]))
    return values
