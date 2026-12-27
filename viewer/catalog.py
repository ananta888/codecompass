"""Bundle validated experimental Qwen keys with their notices."""

import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_overlays import load  # noqa: E402

files, _ = load(Path(__file__).resolve().parents[1] / "docs/lean-qwen-overlays.zip", "qwen")
print(
    json.dumps(
        dict(
            keys={k: base64.b64encode(v).decode() for k, v in files.items() if k.endswith(".gguf")},
            notices="\n".join(v.decode() for k, v in files.items() if not k.endswith(".gguf")),
        )
    )
)
