"""Read operator-provided JSON overrides for isolated roles."""

import json
from pathlib import Path


def _unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate key in role configuration")
    return result


def read_role_config(path):
    if path is None:
        return None
    with Path(path).open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("Role configuration exceeds 16 KiB")
    config = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_keys)
    if not isinstance(config, dict):
        raise ValueError("Role configuration must be a JSON object")
    return config
