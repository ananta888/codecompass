"""Bounded JSON cache of *unlinked* analyses. Never load executable objects."""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from .blood_symbols import REVISION as BLOOD_REVISION
from .blood_symbols import grammar_revision
from .lean_symbols import LeanModule, _Symbol
from .manifest import SnapshotFile
from .polyglot import PARSER_VERSION as ADAPTER_VERSION
from .python_symbols import (
    PythonCallSite,
    PythonImport,
    PythonModuleAnalysis,
    PythonSymbol,
    module_name_for_path,
    symbol_id_for,
)

SCHEMA = "codecompass.analysis.v1"
# Bump on changes to any per-file parser or its data contract. Linking is always fresh.
PARSER_VERSION = f"1-{sys.implementation.cache_tag}-{ADAPTER_VERSION}"
MAX_CACHE_BYTES = 64 * 1024 * 1024


def _json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _digest(path: str, language: str, source_hash: str, data: Any) -> str:
    version = PARSER_VERSION
    if language == "blood":
        version += f":blood-2:{BLOOD_REVISION}:{grammar_revision()}"
    return hashlib.sha256(_json([version, path, language, source_hash, data])).hexdigest()


def _encode(language: str, analysis: Any) -> dict:
    if language == "python":
        return {"module": asdict(analysis[0]), "adapter": json.loads(_json(analysis[1]))}
    if language == "lean":
        return {
            "imports": analysis.imports,
            "symbols": [dict(asdict(s), tokens=sorted(s.tokens)) for s in analysis.symbols],
        }
    # Keep mutable adapter inputs separate from cached results during linking.
    return json.loads(_json(analysis))


def _decode(path: str, language: str, data: dict) -> Any:
    if not isinstance(data, dict):
        raise ValueError("invalid module")
    if language == "python":
        adapter = json.loads(_json(data["adapter"]))
        data = data["module"]
        symbols = tuple(PythonSymbol(**row) for row in data["symbols"])
        imports = tuple(
            replace(PythonImport(**row), names=tuple(tuple(item) for item in row["names"]))
            for row in data["imports"]
        )
        calls = tuple(PythonCallSite(**row) for row in data["call_sites"])
        module = module_name_for_path(path)
        if data["file"] != path or data["module"] != module:
            raise ValueError("wrong module")
        if any(s.file != path or s.module != module or s.symbol_id != symbol_id_for(path, s.qualified_name)
               for s in symbols):
            raise ValueError("wrong symbol identity")
        return PythonModuleAnalysis(path, module, symbols, imports, calls, data["parse_error"]), adapter
    if language == "lean":
        symbols = [replace(_Symbol(**s), tokens=set(s["tokens"])) for s in data["symbols"]]
        if any(s.path != path for s in symbols):
            raise ValueError("wrong Lean path")
        return LeanModule(list(data["imports"]), symbols)
    return json.loads(_json(data))


class AnalysisCache:
    """Reuse only entries bound to the exact path, source bytes, language and parser."""

    def __init__(self, path: Path, enabled: bool = True):
        self.path = path
        self.entries: dict[str, dict] = {}
        self.previous: dict[str, dict] = {}
        self.status = "cold" if enabled else "full"
        self.enabled = enabled
        self.reused = self.invalid = self.parsed = 0
        self.too_large = False
        self.bytes_used = 0
        if enabled:
            self._load()

    def _load(self) -> None:
        try:
            info = self.path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_CACHE_BYTES:
                raise ValueError("unsafe cache")
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            with os.fdopen(os.open(self.path, flags), "rb") as stream:
                if not os.path.samestat(info, os.fstat(stream.fileno())):
                    raise ValueError("changed cache")
                raw = stream.read(MAX_CACHE_BYTES + 1)
            if len(raw) > MAX_CACHE_BYTES:
                raise ValueError("oversized cache")
            payload = json.loads(raw)
            if payload["schema"] != SCHEMA or payload["parser_version"] != PARSER_VERSION:
                self.status = "version_changed"
                return
            if not isinstance(payload["files"], dict):
                raise ValueError("invalid file map")
            self.previous = payload["files"]
            self.status = "warm"
        except FileNotFoundError:
            pass
        except (OSError, KeyError, ValueError, TypeError, RecursionError):
            self.status = "invalid"
            self.invalid += 1

    def analyze(self, file: SnapshotFile, parse: Callable[[], Any]) -> Any:
        old = self.previous.pop(file.path, None)
        if old is not None:
            try:
                if old["sha256"] == file.sha256 and old["language"] == file.language:
                    digest = _digest(file.path, file.language, file.sha256, old["data"])
                    if old["digest"] != digest:
                        raise ValueError("damaged analysis")
                    result = _decode(file.path, file.language, old["data"])
                    self._retain(file.path, old)
                    self.reused += 1
                    return result
            except (TypeError, ValueError, KeyError, RecursionError, AttributeError):
                self.invalid += 1
        result = parse()
        self.parsed += 1
        if not self.too_large:
            data = _encode(file.language, result)
            self._retain(file.path, {
                "sha256": file.sha256, "language": file.language, "data": data,
                "digest": _digest(file.path, file.language, file.sha256, data),
            })
        return result

    def _retain(self, path: str, entry: dict) -> None:
        if self.too_large:
            return
        self.bytes_used += len(_json(entry)) + len(_json(path)) + 2
        if self.bytes_used > MAX_CACHE_BYTES:
            self.too_large = True
            self.entries.clear()
            return
        self.entries[path] = entry

    def commit(self) -> dict[str, Any]:
        """Only publish a cache after a successful index and manifest write."""
        if self.status == "warm" and not self.parsed and not self.invalid and not self.previous:
            return self._summary()
        temp = None
        try:
            raw = _json({"schema": SCHEMA, "parser_version": PARSER_VERSION, "files": self.entries})
            if self.too_large or len(raw) > MAX_CACHE_BYTES:
                self.status = "oversized"
            elif self.path.is_symlink():
                self.status = "unsafe_path"
            else:
                with tempfile.NamedTemporaryFile(dir=self.path.parent, prefix=".cc-analysis-", delete=False) as f:
                    temp = Path(f.name)
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                temp.replace(self.path)
                temp = None
        except OSError:
            self.status = "write_failed"
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        return self._summary()

    def _summary(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled, "cache_status": self.status, "parser_version": PARSER_VERSION,
            "parsed": self.parsed, "reused": self.reused, "removed": len(self.previous), "invalid": self.invalid,
        }
