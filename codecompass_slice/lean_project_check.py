"""Opt-in declaration and axiom audit of *trusted, already built* Lake projects.

Lake configuration and imported Lean modules can execute code. Nothing calls
this adapter during indexing, search, prompt generation or MCP requests.
The result concerns the imported compiled environment, not source freshness,
proof replay, the heuristic graph, or mathematical claims in generated prose.
"""

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

_ALLOWED = {"Classical.choice", "propext", "Quot.sound"}
_NAME = re.compile(r"[^\W\d][\w']*(?:\.[^\W\d][\w']*)*")


def _run(project, probe, timeout):
    with probe.with_suffix(".log").open("w+b") as output:
        with subprocess.Popen(
            ["lake", "env", "lean", "--json", str(probe)],
            cwd=project,
            stdout=output,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            start_new_session=(os.name == "posix"),
        ) as process:
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                else:
                    process.kill()
                raise
        output.seek(0)
        data = output.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Lean output too large")
        return code, data.decode("utf-8")


def _parse(log, names):
    messages = {}
    for line in log.splitlines():
        if not line.startswith("{"):
            continue
        row = json.loads(line)
        if row.get("severity") == "error":
            raise ValueError("Lean reported an error")
        if row.get("severity") == "information":
            n = row["pos"]["line"]
            if n in messages:
                raise ValueError("Multiple messages on the same probe line")
            messages[n] = row["data"].strip()
    result = []
    for i, name in enumerate(names):
        signature = messages.get(2 + 2 * i, "")
        report = messages.get(3 + 2 * i, "")
        if not signature:
            raise ValueError(f"No type for {name}")
        axioms = []
        if report != f"'{name}' does not depend on any axioms":
            match = re.fullmatch(rf"'{re.escape(name)}' depends on axioms:\s*\[([^\]]+)\]", report)
            if not match:
                raise ValueError(f"Unrecognized axiom report for {name}")
            axioms = sorted({a.strip() for a in match[1].split(",")})
        result.append(dict(name=name, signature=signature, axioms=axioms, unexpected=sorted(set(axioms) - _ALLOWED)))
    return result


def check_project(project, module, declarations, *, trusted=False, timeout=30):
    """Inspect explicit declarations in a trusted prebuilt module's environment."""
    if trusted is not True:
        raise ValueError("Running Lake and importing modules requires explicit project trust")
    if not isinstance(declarations, (list, tuple)) or not 1 <= len(declarations) <= 64:
        raise ValueError("Provide 1 to 64 declaration names")
    if any(not isinstance(n, str) or len(n) > 300 or not _NAME.fullmatch(n) for n in (module, *declarations)):
        raise ValueError("Expected plain, optionally qualified Lean identifiers")
    if not 0 < timeout <= 300:
        raise ValueError("Timeout must be positive and at most 300 seconds")
    root = Path(project).resolve()
    obj = (root / ".lake/build/lib/lean").joinpath(*module.split(".")).with_suffix(".olean")
    result = dict(
        schema="codecompass.lean_project_check.v1",
        scope="imported_types_and_axioms",
        module=module,
        requested=list(declarations),
        allowed=sorted(_ALLOWED),
        checked=[],
        status="unavailable",
    )
    if not obj.is_file() or not any((root / f"lakefile.{ext}").is_file() for ext in ("lean", "toml")):
        return dict(result, error="Expected a trusted Lake project and prebuilt .lake/build/lib/lean module")
    lines = [f"import {module}"]
    for name in declarations:
        lines.extend((f"#check @{name}", f"#print axioms {name}"))
    try:
        with obj.open("rb") as src:
            result["module_sha256"] = hashlib.file_digest(src, "sha256").hexdigest()
        with TemporaryDirectory() as folder:
            probe = Path(folder) / "CodeCompassAudit.lean"
            probe.write_text("\n".join(lines) + "\n", encoding="utf-8")
            code, log = _run(root, probe, timeout)
            if code:
                return dict(result, status="failed", error=log[-1200:])
            checked = _parse(log, declarations)
    except subprocess.TimeoutExpired:
        return dict(result, status="timeout", error="Lean audit timed out")
    except OSError as exc:
        return dict(result, error=str(exc))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return dict(result, status="failed", error=str(exc))
    status = "rejected" if any(row["unexpected"] for row in checked) else "accepted"
    return dict(result, status=status, checked=checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--module", required=True)
    parser.add_argument(
        "--trust-project",
        action="store_true",
        required=True,
        help="Allow execution of trusted Lake configuration and imported Lean code",
    )
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("declarations", nargs="+")
    args = parser.parse_args()
    try:
        result = check_project(
            args.project, args.module, args.declarations, trusted=args.trust_project, timeout=args.timeout
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "accepted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
