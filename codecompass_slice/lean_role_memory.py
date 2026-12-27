"""Optional host-private role notes, scoped to an exact source snapshot and task."""

import hashlib
import json
import os
import tempfile
from pathlib import Path

from .lean_slots import ROLES

_REASONS = (
    "format",
    "citations",
    "inference",
    "premise",
    "direction",
    "factor",
    "unsupported",
    "missing_evidence",
    "unclear",
    "finalizer",
    "duplicate",
    "approved",
    "revised",
    "draft",
    "independent",
    "plan",
    "selected",
    "abstained",
)
_FIELDS = {"round", "sender", "recipient", "kind", "reason", "sources"}


def _events(rows):
    """Reject arbitrary model text, injected fields, booleans and unbounded identifiers."""
    if type(rows) is not list or len(rows) > 64:
        raise ValueError("Invalid team event count")
    for e in rows:
        if (
            type(e) is not dict
            or e.keys() != _FIELDS
            or type(e["round"]) is not int
            or not 0 <= e["round"] <= 32
            or e["sender"] not in (*ROLES, "host")
            or e["recipient"] not in ROLES
            or e["kind"] not in ("feedback", "handoff", "decision")
            or e["reason"] not in _REASONS
            or type(e["sources"]) is not list
            or len(e["sources"]) > 10
            or any(type(i) is not int or not 1 <= i <= 10 for i in e["sources"])
        ):
            raise ValueError("Invalid team event")
    return rows


def _write(path, note):
    raw = json.dumps(note, ensure_ascii=False).encode()
    out = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(out.name)
    try:
        with out:
            out.write(raw)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class RoleMemory:
    def __init__(self, reply, settings, *, routes=None):
        self.settings = settings
        self.paths = {}
        self.team_path = None
        enabled = [r for r in ROLES if settings[r]["memory"] != "off"]
        if not enabled:
            return
        root = Path(os.environ.get("CODECOMPASS_ROLE_MEMORY", ""))
        if not root.is_absolute():
            raise ValueError("Set CODECOMPASS_ROLE_MEMORY to a private absolute directory")
        # Namespaces are host settings, never instructions supplied by the model.
        scope = os.getenv("CODECOMPASS_ROLE_MEMORY_SCOPE", "")
        profile = {role: {k: v for k, v in opts.items() if k != "memory"} for role, opts in settings.items()}
        key = json.dumps(
            [scope, routes or {}, profile, reply["manifest_hash"], reply["question"], reply["lean_chain"]],
            sort_keys=True,
        )
        digest = hashlib.sha256(key.encode()).hexdigest()
        if "creator" in enabled:
            enabled.append("team")
        for role in enabled:
            folder = root
            for part in ("", role, digest):
                folder = folder / part
                folder.mkdir(mode=0o700, exist_ok=True)
                if folder.is_symlink() or not folder.is_dir() or folder.stat().st_mode & 0o077:
                    raise ValueError("Role memory requires private directories (0700), no symlinks")
            if role == "team":
                self.team_path = folder / "last.json"
            else:
                self.paths[role] = folder / "last.json"

    def recall_team(self):
        if self.team_path is None or self.settings["creator"]["memory"] != "recall":
            return []
        path = self.team_path
        if path.is_symlink():
            raise ValueError("Unexpected team memory link")
        if not path.exists():
            return []
        if not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError("Expected private team journal")
        with path.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("Team journal exceeds 16 KiB")
        note = json.loads(raw.decode("utf-8"))
        if type(note) is not dict or note.keys() != {"task", "events"} or note["task"] != path.parent.name:
            raise ValueError("Wrong task or malformed team journal")
        return _events(note["events"])

    def save_team(self, events):
        if self.team_path is None:
            return
        if self.team_path.is_symlink():
            raise ValueError("Unexpected team memory link")
        _write(self.team_path, dict(task=self.team_path.parent.name, events=_events(events)))

    def recall(self, role):
        if self.settings[role]["memory"] != "recall":
            return None
        path = self.paths[role]
        if path.is_symlink():
            raise ValueError("Unexpected role memory link")
        if not path.exists():
            return None
        if not path.is_file() or path.stat().st_size > 16384:
            raise ValueError("Invalid role memory")
        note = json.loads(path.read_text(encoding="utf-8"))
        if note["role"] != role or note["task"] != path.parent.name:
            raise ValueError("Wrong role or task")
        # Never replay a previous draft or another agent's judgement as evidence.
        refs = note["visited"]
        if not isinstance(refs, list) or len(refs) > 10 or any(type(i) is not int or not 1 <= i <= 10 for i in refs):
            raise ValueError("Invalid memory references")
        return refs

    def save(self, contexts, decisions):
        for role, path in self.paths.items():
            if role not in contexts:
                continue
            note = dict(role=role, task=path.parent.name, visited=contexts[role]["visited"], decisions=decisions[role])
            _write(path, note)
