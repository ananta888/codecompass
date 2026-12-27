"""Opt-in local training candidates. A veto or an approval is never a training label."""

import hashlib
import json
import os
import tempfile
import uuid
from pathlib import Path


def fingerprint(record):
    data = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


class TrainingTrace:
    def __init__(self, reply):
        root = os.getenv("CODECOMPASS_ROLE_TRACES")
        self.directory = None
        if not root:
            return
        path = Path(root)
        if not path.is_absolute():
            raise ValueError("CODECOMPASS_ROLE_TRACES requires an absolute path")
        path.mkdir(mode=0o700, exist_ok=True)
        if path.is_symlink() or not path.is_dir() or path.stat().st_mode & 0o077:
            raise ValueError("Training data directory must be private (0700)")
        self.directory = path
        self.run_id = uuid.uuid4().hex
        # Keep all revisions of the same question in the same split across runs and models.
        self.task = fingerprint(reply["question"].strip().casefold())
        self.manifest = reply["manifest_hash"]
        self.rows = []

    def add(self, role, stage, turn, messages, result, choices, settings):
        if self.directory is None:
            return
        self.rows.append(
            dict(
                schema="codecompass.role_trace.v1",
                run_id=self.run_id,
                task=self.task,
                manifest=self.manifest,
                role=role,
                stage=stage,
                round=turn,
                index=len(self.rows),
                messages=messages,
                output=result["content"],
                choices=choices,
                settings=settings,
                status="unreviewed",
                inference={k: v for k, v in result.items() if k != "content"},
            )
        )

    def finish(self, team, selected):
        if self.directory is None:
            return
        output = self.directory / (self.run_id + ".jsonl")
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as out:
            tmp = Path(out.name)
        try:
            with tmp.open("w", encoding="utf-8") as stream:
                previous = None
                for item in self.rows:
                    row = dict(
                        item,
                        previous=previous,
                        events=[e for e in team if e["round"] == item["round"]],
                        outcome="selected" if selected else "abstained",
                        selected_role=selected,
                    )
                    previous = fingerprint(row)
                    print(json.dumps(dict(row, id=previous), ensure_ascii=False), file=stream)
            tmp.replace(output)
        finally:
            tmp.unlink(missing_ok=True)
