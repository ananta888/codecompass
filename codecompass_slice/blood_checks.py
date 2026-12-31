"""Opt-in checks only on internally emitted Python, never a module from the repository."""

from __future__ import annotations

import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import TypedDict

from .blood_python import MAX, MIN, Translation
from .blood_symbols import BloodError


class Case(TypedDict):
    args: list[int | bool]
    outcome: str
    result: int | bool | None


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _vectors(program: Translation, hypothesis: bool) -> tuple[list[tuple[int | bool, ...]], str]:
    axes = [(False, True) if kind == "bool" else (MIN, -1, 0, 1, MAX) for kind in program.parameters]
    vectors = set(itertools.product(*axes))
    version = ""
    if hypothesis:
        try:
            from hypothesis import __version__, given, settings
            from hypothesis import strategies as st
        except ImportError as exc:
            raise BloodError("install the blood-tests extra for Hypothesis") from exc
        version = __version__
        strategies = [st.booleans() if kind == "bool" else st.integers(MIN, MAX) for kind in program.parameters]

        @settings(max_examples=100, derandomize=True, database=None, deadline=None)
        @given(st.tuples(*strategies))
        def collect(args: tuple[int | bool, ...]) -> None:
            vectors.add(args)

        collect()
    return sorted(vectors), version


def run_cases(program: Translation, hypothesis: bool) -> tuple[list[Case], str]:
    vectors, version = _vectors(program, hypothesis)
    return run_vectors(program, vectors), version


def run_vectors(program: Translation, vectors: list[tuple[int | bool, ...]]) -> list[Case]:
    """Only the fixed template and validated identifiers/operators reach the isolated child."""
    driver = f"""
import builtins as _b
import json as _json
for _args in {vectors!r}:
    try:
        _value = {program.name}(*_args)
    except (ValueError, AssertionError, OverflowError) as _error:
        _b.print(_json.dumps(_b.dict(args=_args, outcome=_b.str(_error), result=None)))
    else:
        _b.print(_json.dumps(_b.dict(args=_args, outcome="returned", result=_value)))
"""
    with tempfile.TemporaryDirectory() as folder:
        try:
            run = subprocess.run(
                [sys.executable, "-I", "-S", "-"],
                cwd=folder,
                env={},
                timeout=5,
                input=program.python + driver,
                capture_output=True,
                text=True,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BloodError("Python tests timed out") from exc
    if run.returncode or len(run.stdout.splitlines()) != len(vectors):
        raise BloodError("Python test harness failed")
    return [json.loads(row) for row in run.stdout.splitlines()]


def crosshair(program: Translation) -> dict[str, str]:
    if not any(row["role"] == "ensures" for row in program.mapping):
        raise BloodError("CrossHair needs an ensures clause")
    try:
        tool_version = version("crosshair-tool")
    except PackageNotFoundError as exc:
        raise BloodError("install the blood-tests extra for CrossHair") from exc
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "candidate.py").write_text(program.python, encoding="utf-8")
        try:
            run = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-m",
                    "crosshair",
                    "check",
                    "candidate.py",
                    "--report_all",
                    "--per_condition_timeout",
                    "4",
                ],
                cwd=folder,
                env={"HOME": folder},
                timeout=25,
                capture_output=True,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BloodError("CrossHair timed out") from exc
    if run.returncode not in {0, 1} or b"No module named" in run.stderr or not run.stdout.strip():
        raise BloodError("CrossHair unavailable or failed in isolated Python")
    status = "counterexample" if run.returncode else "no_counterexample_reported"
    if run.returncode and b"error:" not in run.stdout:
        raise BloodError("unrecognized CrossHair failure")
    return {
        "status": status,
        "version": tool_version,
        "output": run.stdout.decode(errors="replace")[:2000],
        "output_sha256": digest(run.stdout + run.stderr),
    }
