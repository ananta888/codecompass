"""Isolated output adapters. Keep one GGUF projection resident per model."""

import hashlib
import io
import json
import statistics
import sys
import time
from pathlib import Path


class HeadBank:
    def __init__(self, model_sha, dim, vocab):
        self.model_sha = model_sha
        self.dim = dim
        self.vocab = vocab
        self.adapters = {}

    def add(self, name, path, digest):
        import numpy as np

        if not name or name in self.adapters:
            raise ValueError("adapter name missing or already registered")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("adapter file changed")
        with np.load(io.BytesIO(raw), allow_pickle=False) as d:
            if str(d["model"]) != self.model_sha:
                raise ValueError("wrong GGUF")
            a, b, c, s = (d[k] for k in ("A", "B", "columns", "scale"))
        if (
            a.shape != (self.dim, 8)
            or b.shape != (8, c.size)
            or c.ndim != 1
            or not c.size
            or c.dtype.kind not in "iu"
            or c.min() < 0
            or c.max() >= self.vocab
            or np.unique(c).size != c.size
            or s.shape != ()
            or not 0 < float(s) < float("inf")
            or any(not np.isfinite(x).all() for x in (a, b))
        ):
            raise ValueError("invalid output adapter")
        for value in (a, b, c, s):
            value.setflags(write=False)
        self.adapters[name] = (a, b, c, s)

    def project(self, name, hidden, frozen_logits):
        """Pass original, unmodified logits on every call. No shared current adapter."""
        import numpy as np

        x = np.asarray(hidden, dtype=np.float32)
        result = np.array(frozen_logits, dtype=np.float32, copy=True)
        if x.shape[-1] != self.dim or result.shape != (*x.shape[:-1], self.vocab):
            raise ValueError("projection shape")
        if name is not None:
            a, b, c, s = self.adapters[name]
            result[..., c] += ((x / s) @ a) @ b
        if not np.isfinite(result).all():
            raise ValueError("nonfinite logits")
        return result


def benchmark(model, work, name):
    import gguf
    import numpy as np

    with model.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    reader = gguf.GGUFReader(model)
    tensors = {t.name: t for t in reader.tensors}
    w = tensors.get("output.weight", tensors["token_embd.weight"])
    dim, vocab = map(int, w.shape)
    with np.load(work / f"{name}-s2.npz", allow_pickle=False) as data:
        if str(data["model"]) != sha:
            raise ValueError("wrong state")
        x = data["x"][data["groups"] == "test"][0]
    logits = np.empty(vocab, dtype=np.float32)
    for k in range(0, vocab, 4096):
        logits[k : k + 4096] = gguf.dequantize(w.data[k : k + 4096], w.tensor_type) @ x
    bank = HeadBank(sha, dim, vocab)
    sizes = []
    load = []
    keys = []
    for j in [*range(8), "joint"]:
        folder = work / (f"{name}-head{j}" if j != "joint" else f"{name}-joint")
        info = json.loads((folder / "report.json").read_text())
        if j == "joint":
            path = folder / "joint.npz"
            digest = info["sha256"]
        else:
            step = info["selected"]
            if step == 0:
                continue
            path = folder / f"lesson-{step}.npz"
            digest = info["checkpoints"][step]["sha256"]
        sizes.append(path.stat().st_size)
        keys.append(str(j))
        t = time.perf_counter_ns()
        bank.add(str(j), path, digest)
        load.append((time.perf_counter_ns() - t) / 1e6)
    expected = {k: bank.project(k, x, logits) for k in keys}
    if np.array_equal(expected[keys[0]], expected["joint"]):
        raise ValueError("no change")
    times = []
    for cycle in range(100):
        for k in [*keys, None]:
            t = time.perf_counter_ns()
            v = bank.project(k, x, logits)
            times.append((time.perf_counter_ns() - t) / 1e6)
            if not np.array_equal(v, logits if k is None else expected[k]):
                raise ValueError("state leak")
    return dict(
        model=sha,
        adapters=keys,
        bytes=sizes,
        load_ms=load,
        median_load_ms=statistics.median(load),
        switch_and_apply_median_ms=statistics.median(times),
        p95_ms=float(np.percentile(times, 95)),
        calls=len(times),
        scope="cached hidden state and frozen logits, no transformer pass",
    )


if __name__ == "__main__":
    print(json.dumps(benchmark(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]), indent=2))
