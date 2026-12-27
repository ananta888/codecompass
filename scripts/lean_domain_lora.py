"""Fit experimental, additive first-layer key adapters from whole-file token pairs.

The objective is context regression in frozen lexical features, not LM loss.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_domains import DOMAINS, domain

WINDOWS = {"planner": (-16, 16), "creator": (1, 2), "critic": (-2, -1), "verifier": (-1, 1), "finalizer": (-4, 4)}
TARGET = "blk.0.attn_k.weight"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def batches(paths):
    for group in DOMAINS:
        idx = [i for i, path in enumerate(paths) if domain(str(path)) == group]
        idx.sort(key=lambda i: hashlib.sha256(str(paths[i]).encode()).digest())
        if len(idx) < 2:
            raise ValueError("Too few files in " + group)
        yield group, (idx[::2], idx[1::2])


def stats(parts, windows, x, y):
    import numpy as np
    from scipy.sparse import coo_matrix

    # No context crosses a source-file boundary.
    counts = None
    for gap in windows:
        n = abs(gap)
        src = np.concatenate([p[:-n] for p in parts])
        dst = np.concatenate([p[n:] for p in parts])
        if gap < 0:
            src, dst = dst, src
        m = coo_matrix((np.ones(len(src), dtype=np.float32), (src, dst)), shape=(len(x), len(x))).tocsr()
        counts = m if counts is None else counts + m
    freq = np.asarray(counts.sum(1)).reshape(-1)
    if freq.sum() == 0:
        raise ValueError("No usable token pairs")
    return (x.T * freq) @ x, x.T @ (counts @ y), int(freq.sum())


def solve(gram, cross, input_basis, output_basis, rank, rate):
    import numpy as np

    if not 0 < rate <= 1 or not 1 <= rank <= min(cross.shape):
        raise ValueError("Invalid rank or rate")
    ridge = np.eye(len(gram)) * np.trace(gram) / len(gram) * 0.01
    chol = np.linalg.cholesky(gram + ridge)
    u, s, vt = np.linalg.svd(np.linalg.solve(chol, cross), full_matrices=False)
    left = np.linalg.solve(chol.T, u[:, :rank]) * np.sqrt(s[:rank] * rate)
    right = vt[:rank].T * np.sqrt(s[:rank] * rate)
    delta = left @ right.T
    gain = float((2 * rate * cross * delta - delta * (gram @ delta)).sum())
    if not np.isfinite(gain) or gain <= 0:
        raise ValueError("No context fit")
    return (input_basis @ left).T, output_basis @ right, gain


def write(path, arch, tag, a, b):
    import gguf
    import numpy as np

    w = gguf.GGUFWriter(path, arch)
    w.add_type(gguf.GGUFType.ADAPTER)
    w.add_string(gguf.Keys.Adapter.TYPE, "lora")
    w.add_float32(gguf.Keys.Adapter.LORA_ALPHA, float(a.shape[0]))
    w.add_name("Lean " + tag)
    for name, value in (("lora_a", a), ("lora_b", b)):
        tensor = np.ascontiguousarray(value, dtype=np.float16)
        if not np.isfinite(tensor).all() or not np.any(tensor):
            raise ValueError("Bad adapter")
        w.add_tensor(TARGET + "." + name, tensor)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()


def train(model, token_file, dest, rank=4, rate=0.05):
    import gguf
    import numpy as np

    with np.load(token_file, allow_pickle=False) as data:
        raw, offsets, paths = data["tokens"], data["offsets"], data["paths"]
        corpus = str(data["sha256"])
        if len(paths) + 1 != len(offsets) or len(set(paths)) != len(paths) or int(data["roundtrips"]) != len(paths):
            raise ValueError("Invalid file mapping")
        if offsets[0] != 0 or offsets[-1] != len(raw) or np.any(np.diff(offsets) < 0):
            raise ValueError("Invalid offsets")
        for key, z in (("token_sha256", raw), ("offsets_sha256", offsets)):
            if hashlib.sha256(z.tobytes()).hexdigest() != str(data[key]):
                raise ValueError("Token cache changed")
        manifest = json.dumps(
            list(zip(paths.tolist(), data["file_sha256"].tolist(), strict=True)),
            separators=(",", ":"),
            ensure_ascii=False,
        )
        if hashlib.sha256(manifest.encode()).hexdigest() != corpus:
            raise ValueError("Manifest mismatch")
        if str(data["model_sha256"]) != digest(model):
            raise ValueError("Wrong base for tokens")
        model_hash = str(data["model_sha256"])
    ids, inv = np.unique(raw, return_inverse=True)
    tokens = inv.reshape(-1).astype(np.int32)
    reader = gguf.GGUFReader(model)
    arch = reader.get_field("general.architecture").contents()
    tensors = {t.name: t for t in reader.tensors}
    weight = tensors["token_embd.weight"]
    dim, vocab = map(int, weight.shape)
    if arch not in ("qwen3", "dory2") or ids.min() < 0 or ids.max() >= vocab:
        raise ValueError("Unsupported base")
    rng = np.random.default_rng(42)

    def basis(n):
        return np.linalg.qr(rng.standard_normal((n, 64), dtype=np.float32), mode="reduced")[0]

    def tensor(name):
        t = tensors[name]
        return gguf.dequantize(t.data, t.tensor_type).copy()

    norm = tensor("blk.0.attn_norm.weight")
    k = tensor(TARGET)
    ib = basis(dim)
    ob = basis(k.shape[0])
    proj = k.T @ ob
    x = np.empty((len(ids), 64), np.float32)
    y = np.empty_like(x)
    for start in range(0, len(ids), 256):
        block = ids[start : start + 256]
        e = gguf.dequantize(weight.data[block], weight.tensor_type)
        h = e * norm / np.sqrt((e**2).mean(axis=1, keepdims=True) + 1e-6)
        x[start : start + len(block)] = h @ ib
        y[start : start + len(block)] = h @ proj
    tensors.clear()
    del weight, reader
    report = dict(
        schema="codecompass.domain_lora.v1",
        arch=arch,
        base_sha256=model_hash,
        corpus_sha256=corpus,
        files=len(paths),
        tokens=len(tokens),
        active_vocab=len(ids),
        rank=rank,
        rate=rate,
        target=TARGET,
        objective="projected_neighbor_key_regression",
        release="experimental",
        domains={},
    )
    dest.mkdir(mode=0o700)
    for group, stages in [*batches(paths), ("all", (list(range(len(paths))),))]:
        accum = {}
        index = report["domains"][group] = []
        for num, idx in enumerate(stages, 1):
            parts = [tokens[offsets[i] : offsets[i + 1]] for i in idx]
            entry = dict(step=num, new_files=[str(paths[i]) for i in idx], new_tokens=sum(map(len, parts)), roles={})
            index.append(entry)
            for role, windows in WINDOWS.items():
                current = stats(parts, windows, x, y)
                if role in accum:
                    current = tuple(a + b for a, b in zip(accum[role], current, strict=True))
                accum[role] = current
                gram, cross, n = current
                a, b, gain = solve(gram, cross, ib, ob, rank, rate)
                tag = f"{group}-{num}-{role}"
                path = dest / (tag + ".gguf")
                write(path, arch, tag, a, b)
                entry["roles"][role] = dict(
                    file=path.name,
                    sha256=digest(path),
                    bytes=path.stat().st_size,
                    offsets=windows,
                    context_pairs=n,
                    pre_cast_training_loss_reduction=gain / n,
                )
            print(arch, group, num, len(idx), entry["new_tokens"], flush=True)
    (dest / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("model", "tokens", "output"):
        p.add_argument(key, type=Path)
    p.add_argument("--rank", type=int, default=4)
    p.add_argument("--rate", type=float, default=0.05)
    args = p.parse_args()
    train(args.model, args.tokens, args.output, args.rank, args.rate)
