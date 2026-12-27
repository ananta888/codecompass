"""Export a CodeCompass output adapter as GGUF, keeping the base immutable."""

import argparse
import hashlib
import json
from pathlib import Path

import gguf
import numpy as np


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def export(model, adapter, destination):
    if destination.exists():
        raise FileExistsError(destination)
    sha = digest(model)
    r = gguf.GGUFReader(model)
    tensors = {t.name: t for t in r.tensors}
    w = tensors.get("output.weight", tensors["token_embd.weight"])
    dim, vocab = map(int, w.shape)
    arch = r.get_field("general.architecture").contents()
    with np.load(adapter, allow_pickle=False) as d:
        if str(d["model"]) != sha:
            raise ValueError("Wrong base model")
        a, b, c = d["A"] / d["scale"], d["B"], d["columns"]
        if (
            a.shape != (dim, 8)
            or b.shape != (8, len(c))
            or len(set(c)) != len(c)
            or min(c) < 0
            or max(c) >= vocab
            or not np.isfinite(a).all()
            or not np.isfinite(b).all()
        ):
            raise ValueError("Invalid head")
    dense = np.zeros((vocab, 8), np.float32)
    dense[c] = b.T
    out = gguf.GGUFWriter(destination, arch)
    out.add_type("adapter")
    out.add_string("adapter.type", "lora")
    out.add_float32("adapter.lora.alpha", 8.0)
    out.add_string("general.name", "CodeCompass " + adapter.stem)
    out.add_string("codecompass.base_sha256", sha)
    out.add_tensor("output.weight.lora_a", a.T.astype(np.float32).copy())
    out.add_tensor("output.weight.lora_b", dense)
    out.write_header_to_file()
    out.write_kv_data_to_file()
    out.write_tensors_to_file()
    out.close()
    weights = {t.name: t.data for t in gguf.GGUFReader(destination).tensors}
    x = np.random.default_rng(42).standard_normal(dim).astype(np.float32)
    projected = (x @ weights["output.weight.lora_a"].T) @ weights["output.weight.lora_b"].T
    target = np.zeros(vocab, np.float32)
    target[c] = x @ a @ b
    np.testing.assert_allclose(projected, target, atol=2e-5, rtol=2e-5)
    field = r.tensors[-1].field
    print(
        json.dumps(
            dict(
                architecture=arch,
                base=sha,
                adapter=digest(destination),
                size=model.stat().st_size,
                tied="output.weight" not in tensors,
                header_end=field.offset + sum(p.nbytes for p in field.parts),
                data=r.data_offset,
                offset=w.data_offset,
                length=w.n_bytes,
                shape=[dim, vocab],
                quant=int(w.tensor_type),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("model", "adapter", "destination"):
        parser.add_argument(key, type=Path)
    export(**vars(parser.parse_args()))
