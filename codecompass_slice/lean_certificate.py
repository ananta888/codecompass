"""Kernel-check a finite dependency certificate, never repository Lean or model text.

The trusted host chooses a Lean 4 installation. Only bounded natural numbers
cross into a fixed Lean template. This checks the extracted graph, not the
correctness of extraction, the original theorem, or the user's explanation.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path

_CHECKS = ["source_precedence", "root_closure", "local_precedence", "step_source_coverage"]

# 'demanded' rejects unrelated rows. 'ordered' ensures a demanded dependency
# cannot be missing, appear twice as a row, or depend on itself transitively.
_PRELUDE = """
set_option maxRecDepth 8192
set_option maxHeartbeats 1000000
abbrev Row := Nat × List Nat

def ordered (seen : List Nat) : List Row → Bool
  | [] => true
  | (n, deps) :: rest =>
    !(seen.contains n) && deps.all (fun d => seen.contains d) && ordered (n :: seen) rest

def demanded (needed : List Nat) : List Row → Bool
  | [] => true
  | (n, deps) :: rest =>
    needed.contains n && demanded (deps ++ needed) rest

def localOK (deps : List Nat) (rows : List (Nat × List Nat × List Nat)) : Bool :=
  let ids := rows.map Prod.fst
  let refs := rows.flatMap (fun x => x.2.2)
  ids == List.range rows.length &&
    rows.all (fun x => x.2.1.all (fun n => decide (n < x.1))) &&
    refs.all (fun id => deps.contains id) && deps.all (fun id => refs.contains id)
"""


def _require(ok):
    if not ok:
        raise ValueError("Malformed or incomplete dependency graph")


def _number(value, *, local=False):
    _require(type(value) is int and (0 <= value < 96 if local else 1 <= value <= 10))
    return value


def _ids(values, *, local=False):
    _require(type(values) is list and len(values) <= (96 if local else 10))
    return [_number(v, local=local) for v in values]


def _program(chain):
    _require(chain["schema"] == "codecompass.lean_chain.v1" and chain["warnings"] == [])
    nodes = chain["nodes"]
    _require(isinstance(nodes, list) and 1 <= len(nodes) <= 10)
    by_id = {_number(node["number"]): node for node in nodes}
    _require(len(nodes) == len(by_id))
    order = _ids(chain["order"])
    _require(order and order[-1] == 1)
    graph, proofs = [], []
    for n in order:
        node = by_id[n]
        uses = _ids(node["uses"])
        graph.append((n, uses))
        steps = node["steps"]
        _require(isinstance(steps, list) and 1 <= len(steps) <= 96)
        rows = []
        for step in steps:
            _require(step["kind"] != "hole")
            rows.append((_number(step["index"], local=True), _ids(step["depends"], local=True), _ids(step["sources"])))
        proofs.append(f"theorem local{n} : localOK {uses} {rows} = true := by decide")
    return (
        _PRELUDE
        + f"""
def graph : List Row := {graph}
theorem sourceOK : (ordered [] graph && demanded [1] graph.reverse) = true := by decide
"""
        + "\n".join(proofs)
        + "\n#print axioms sourceOK\n"
    )


def certify(chain, *, lean="lean", timeout=90):
    """Check only the source slice reachable from card 1. Never accept Lean options via MCP."""
    result = dict(scope="dependency_graph_only", checked=[], error=None)
    try:
        program = _program(chain)
    except (ValueError, KeyError, TypeError):
        return dict(result, status="rejected", error="Invalid chain, unresolved warnings or missing evidence")
    result["certificate_sha256"] = hashlib.sha256(program.encode()).hexdigest()
    binary = shutil.which(lean)
    if not binary or Path(binary).name not in {"lean", "lean.exe"}:
        return dict(result, status="unavailable", error="Lean 4 not found")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run = subprocess.run(
                [str(Path(binary).absolute()), "-j1", "--stdin"],
                input=program,
                cwd=tmp,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
    except subprocess.TimeoutExpired:
        return dict(result, status="timeout", error="Lean verification timeout")
    except OSError:
        return dict(result, status="error", error="Lean could not be started")
    if run.returncode:
        return dict(result, status="rejected", error="Lean did not accept the generated graph certificate")
    if "'sourceOK' does not depend on any axioms" not in run.stdout:
        return dict(result, status="error", error="Missing Lean kernel acknowledgement")
    return dict(result, status="verified", checked=list(_CHECKS))
