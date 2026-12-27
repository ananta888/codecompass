"""Offline typed replay for host-specified operations. No provider SDK or execution of input code."""

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, localcontext

SCHEMA = "codecompass.reader_replay.v1"
REASONS = {"missing", "ambiguous", "contradiction", "partial", "unsupported", "out_of_domain"}
OPS = {
    "copy": (1, "text"),
    "same": (2, "boolean"),
    "days": (2, "days"),
    "days_inclusive": (2, "days"),
    "elapsed_seconds": (2, "seconds"),
    "sum_eur_de": (2, "EUR"),
    "sum_eur_en": (2, "EUR"),
}
ENVELOPE = {
    "schema",
    "scope",
    "revision",
    "document",
    "engine",
    "status",
    "answer",
    "program",
    "confidence",
    "error",
    "abstain",
}


@dataclass(frozen=True)
class Request:
    """Trusted question interpretation from a host policy or an independent fixture."""

    scope: str
    revision: str
    document: str
    engine: str
    operation: str
    ranges: tuple[tuple[int, int], ...]
    reason: str | None = None

    def binding(self):
        raw = self.document.encode("utf-8")
        if len(raw) > 262144 or not self.scope or not self.revision or not self.engine:
            raise ValueError("unbound source")
        return dict(
            schema=SCHEMA,
            scope=self.scope,
            revision=self.revision,
            document=hashlib.sha256(raw).hexdigest(),
            engine=self.engine,
        )

    def spans(self):
        raw = self.document.encode("utf-8")
        spans = []
        for start, end in self.ranges:
            if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(raw) or end - start > 512:
                raise ValueError("invalid span")
            spans.append(dict(start=start, end=end, quote=raw[start:end].decode("utf-8")))
        return spans


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def _date(value):
    if not re.fullmatch(r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", value):
        raise ValueError("ambiguous date")
    return datetime.strptime(value, "%d.%m.%Y").date()


def _instant(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}[+-][0-9]{2}:[0-5][0-9]", value):
        raise ValueError("explicit offset required")
    return datetime.fromisoformat(value)


def _amount(value, sep):
    if not re.fullmatch(r"-?[0-9]{1,12}" + re.escape(sep) + r"[0-9]{2} EUR", value):
        raise ValueError("invalid currency or precision")
    return Decimal(value[:-4].replace(sep, "."))


def _execute(op, spans):
    arity, kind = OPS[op]
    if len(spans) != arity:
        raise ValueError("wrong arity")
    args = [s["quote"] for s in spans]
    if op == "copy":
        value = args[0]
    elif op == "same":
        value = args[0] == args[1]
    elif op in ("days", "days_inclusive"):
        value = (_date(args[1]) - _date(args[0])).days
        if value < 0:
            raise ValueError("reversed")
        value += int(op == "days_inclusive")
    elif op == "elapsed_seconds":
        value = int((_instant(args[1]) - _instant(args[0])).total_seconds())
        if value < 0:
            raise ValueError("reversed")
    elif op in ("sum_eur_de", "sum_eur_en"):
        with localcontext() as ctx:
            ctx.prec = 24
            amount = sum(_amount(arg, "," if op == "sum_eur_de" else ".") for arg in args)
            if abs(amount) >= 10**12:
                raise ValueError("overflow")
            value = format(amount, ".2f")
    else:
        raise ValueError("unsupported operation")
    return dict(type=kind, value=value)


def _validate(request, r):
    if type(r) is not dict or set(r) != ENVELOPE or any(r[k] != v for k, v in request.binding().items()):
        return "binding"
    if r["status"] == "error":
        if r["error"] in ("timeout", "unavailable", "unsupported") and all(
            r[k] is None for k in ("confidence", "answer", "program", "abstain")
        ):
            return "provider_error"
        return "schema"
    if r["error"] is not None:
        return "schema"
    if r["status"] == "abstain":
        if r["abstain"] not in REASONS or any(r[k] is not None for k in ("confidence", "answer", "program")):
            return "schema"
        return "abstained" if request.reason == r["abstain"] else "unexpected_abstention"
    if r["status"] != "answer" or r["abstain"] is not None:
        return "schema"
    score = r["confidence"]
    if score is not None and (type(score) not in (int, float) or not 0 <= score <= 1):
        return "schema"
    if request.reason is not None:
        return "unsupported_claim"
    p = r["program"]
    if type(p) is not dict or set(p) != {"op", "args"} or p["op"] not in OPS or type(p["args"]) is not list:
        return "program"
    if len(p["args"]) != OPS[p["op"]][0]:
        return "program"
    for span in p["args"]:
        if type(span) is not dict or type(span.get("start")) is not int or type(span.get("end")) is not int:
            return "span"
    if p["args"] != request.spans():
        return "span"
    if p["op"] != request.operation:
        return "wrong_operation"
    expected = _execute(p["op"], p["args"])
    actual = r["answer"]
    if actual != expected or type(actual["value"]) is not type(expected["value"]):
        return "wrong_value"
    return "matched"


def depth_ok(wire, limit):
    """Bound nesting before allocating a JSON tree. JSON decoder checks syntax."""
    depth = 0
    quoted = escaped = False
    for ch in wire:
        if escaped:
            escaped = False
        elif quoted and ch == 92:
            escaped = True
        elif ch == 34:
            quoted = not quoted
        elif not quoted:
            if ch in b"[{":
                depth += 1
                if depth > limit:
                    return False
            elif ch in b"]}":
                depth -= 1
                if depth < 0:
                    return False
    return depth == 0


def replay(request, wire):
    """Only 'matched' confirms the typed operation. Never return untrusted text on failure."""
    if type(wire) is not bytes or len(wire) > 8192 or not depth_ok(wire, 4):
        return "budget"
    try:
        # Fixed-size JSON envelope, one operation, at most two non-recursive source leaves.
        return _validate(request, json.loads(wire.decode("utf-8"), object_pairs_hook=_unique))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError, ArithmeticError):
        return "invalid"


def calibration(samples):
    """Pairs (forecast, correct) for answered cases only. Fixed bins include probability one."""
    buckets = [[] for _ in range(10)]
    brier = 0
    count = 0
    for probability, correct in samples:
        if type(probability) not in (int, float) or not 0 <= probability <= 1 or type(correct) is not bool:
            raise ValueError("invalid forecast")
        buckets[min(9, math.floor(probability * 10))].append(probability - int(correct))
        brier += (probability - int(correct)) ** 2
        count += 1
    return dict(
        n=count,
        brier=brier / count if count else None,
        ece=sum(abs(sum(b)) for b in buckets) / count if count else None,
    )
