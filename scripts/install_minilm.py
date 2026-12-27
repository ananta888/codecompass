"""Install the pinned multilingual encoder. This explicit command needs network access."""

import argparse
import os
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.embeddings import MODEL, REVISION, verified


def install(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, remote in (("tokenizer.json", "tokenizer.json"), ("model.onnx", "onnx/model_quint8_avx2.onnx")):
        dest = directory / name
        if dest.exists():
            if verified(dest):
                continue
            raise ValueError(f"{dest} already exists with different contents. Select a clean directory.")
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            local = Path(tmp) / name
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{remote}"
            with urllib.request.urlopen(url, timeout=120) as response, local.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            if not verified(local):
                raise ValueError(f"Digest mismatch: {name}")
            os.replace(local, dest)
    print(f"Verified {MODEL} at {directory.resolve()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    install(parser.parse_args().directory)
