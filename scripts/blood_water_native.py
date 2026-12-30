"""Linux-only runner for the pinned water fixture. No repository mount or host fallback."""

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from codecompass_slice.blood_compiler import _sandbox
from codecompass_slice.blood_symbols import BloodError

ROOT = Path(__file__).resolve().parents[1]
PINS = json.loads((ROOT / "docs/blood-water-sources.json").read_bytes())
NAMES = ("surface", "underground")
DOMAIN = range(16)


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _tree(root: Path, folder: str) -> str:
    index = hashlib.sha256()
    for path in sorted((root / folder).rglob("*"), key=lambda p: p.as_posix()):
        if path.is_symlink():
            if (
                folder == "std-store"
                or path.readlink() != Path("clang")
                or path.name not in {"clang++", "clang-18", "clang-cpp"}
            ):
                raise BloodError("unexpected toolchain symlink")
        elif path.is_file():
            index.update(f"{sha(path)}  {path.relative_to(root)}\n".encode())
    return index.hexdigest()


def validate_tools(root: Path) -> None:
    pin = PINS["compiler"]
    clang = PINS["clang"]
    if (
        sha(root / "blood") != pin["binary_sha256"]
        or sha(root / "LICENSE") != pin["license_sha256"]
        or _tree(root, "std-store") != pin["store_sha256"]
        or _tree(root, clang["root"]) != clang["tree_sha256"]
    ):
        raise BloodError("unexpected compiler, license, store or Clang digest")


def harness() -> str:
    # Each row has its own test. Native output contains no Python predictions.
    lines = ["namespace water"]
    for x in DOMAIN:
        lines.append(f'test "row_{x}" {{')
        for capacity in DOMAIN:
            for name in NAMES:
                lines.append(f"    let _ = dbg({name}({x}, {capacity}))")
        lines.append("}")
    return "\n".join(lines) + "\n"


def observations(report: dict) -> list[list[int]]:
    if (
        report["ok"] is not True
        or report["requested_engine"] != "native"
        or report["executed"] != 16
        or report["passed"] != 16
        or report["cached"] != 0
        or len(report["choices"]) != 16
        or report["refusals"]
    ):
        raise BloodError("incomplete native run")
    rows = {choice["name"]: choice for choice in report["choices"]}
    pairs = []
    for x in DOMAIN:
        choice = rows.get(f"water.row_{x}")
        if not choice or choice["engine"] != "native" or choice["cached"]:
            raise BloodError("missing native row")
        obs = choice["observation"]
        if obs["engine"] != "native" or obs["stop"] != "Complete" or obs["ran"] != 1:
            raise BloodError("incomplete native observation")
        lines = obs["stderr"].splitlines()
        if len(lines) != 32:
            raise BloodError("incomplete output row")
        values = []
        for offset, line in enumerate(lines):
            number = 3 + x * 34 + offset
            match = re.fullmatch(rf"water_tests\.blood:{number}: (-?\d+)", line)
            if not match:
                raise BloodError("unexpected native output position")
            values.append(int(match[1]))
        pairs.extend([values[i : i + 2] for i in range(0, 32, 2)])
    return pairs


def native(tools: Path, out: Path) -> list[list[int]]:
    validate_tools(tools)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "state").mkdir()
        (root / "src").mkdir()
        (root / "blood").write_bytes((tools / "blood").read_bytes())
        if sha(root / "blood") != PINS["compiler"]["binary_sha256"]:
            raise BloodError("changed compiler")
        (root / "blood").chmod(0o500)
        for file, expected in PINS["fixture"].items():
            staged = root / "src" / file
            staged.write_bytes((out / "sources" / file).read_bytes())
            if sha(staged) != expected:
                raise BloodError("unexpected fixture")
        command = _sandbox(root, tools / "blood")
        # Native linking exceeds the VM adapter's 8 MiB per-file limit.
        command[command.index("--fsize=8388608")] = "--fsize=67108864"
        before_exec = command.index("/usr/bin/prlimit")
        command[before_exec:before_exec] = [
            "--ro-bind",
            str(tools / PINS["clang"]["root"]),
            "/llvm",
            "--setenv",
            "PATH",
            "/llvm/bin:/usr/bin",
        ]

        def invoke(file: str, *args: str) -> bytes:
            with (out / file).open("xb") as stream:
                result = subprocess.run(
                    [*command, *args],
                    cwd=root,
                    env={},
                    stdin=subprocess.DEVNULL,
                    stdout=stream,
                    stderr=subprocess.PIPE,
                    timeout=30,
                    check=False,
                )
            if result.returncode:
                raise BloodError(f"isolated {file} failed ({result.returncode}): {result.stderr[:300]!r}")
            return (out / file).read_bytes()

        checked = json.loads(invoke("check.json", "--json", "check"))
        if checked["ok"] is not True or checked["stage"] != "check" or checked["defs"] != 2:
            raise BloodError("compiler did not check both definitions")
        signatures = invoke("map.txt", "--read-only-store", "map", "--sig", "water.*")
        definitions = invoke("show.txt", "--read-only-store", "show", "water.surface", "water.underground")
        for name in NAMES:
            if (
                f"fn water.{name}(".encode() not in signatures
                or f"// water.{name}  {name}.blood".encode() not in definitions
            ):
                raise BloodError("missing definition evidence")
        test = harness().encode()
        (out / "water_tests.blood").write_bytes(test)
        (root / "src/water_tests.blood").write_bytes(test)
        return observations(
            json.loads(invoke("native.json", "--json", "test", "--offline", "--engine", "native", "--show-output"))
        )
