"""Experimental, external output-only LoRA. Teacher forcing over the complete frozen vocabulary."""

import hashlib
import json
import sys
from pathlib import Path


def apply_head(logits, states, adapter, model_sha):
    import numpy as np

    if str(adapter["model"]) != model_sha:
        raise ValueError("Wrong base model")
    result = np.array(logits, dtype=np.float32, copy=True)
    cols = adapter["columns"]
    if len(np.unique(cols)) != len(cols) or cols.min() < 0 or cols.max() >= result.shape[-1]:
        raise ValueError("bad vocabulary")
    result[..., cols] += ((states / adapter["scale"]) @ adapter["A"]) @ adapter["B"]
    if not np.isfinite(result).all():
        raise ValueError("invalid result")
    return result


def train(model, file, dest, previous=None):
    import gguf
    import numpy as np
    from scipy.special import logsumexp

    with model.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    with np.load(file, allow_pickle=False) as data:
        if str(data["model"]) != sha:
            raise ValueError("wrong model")
        source = str(data["source"])
        x, y, tags, ids = [data[k] for k in ("x", "y", "groups", "ids")]
    stages = ["train1", "train2", "validation", "test"]
    if set(tags) != set(stages) or any(len(set(tags[ids == i])) != 1 for i in set(ids)):
        raise ValueError("split leakage")
    dest.mkdir(mode=0o700)
    reader = gguf.GGUFReader(model)
    tensors = {t.name: t for t in reader.tensors}
    w = tensors.get("output.weight", tensors["token_embd.weight"])
    dim, vocab = map(int, w.shape)
    if dim != x.shape[1] or y.min() < 0 or y.max() >= vocab or not np.isfinite(x).all():
        raise ValueError("shape or vocab mismatch")
    # No validation or test token can add a trainable output row.
    trainmask = np.isin(tags, stages[:2])
    columns = np.unique(y[trainmask])
    if previous:
        with np.load(previous, allow_pickle=False) as old:
            if str(old["model"]) != sha:
                raise ValueError("Wrong previous model")
            columns = np.union1d(columns, old["columns"])
            if columns.min() < 0 or columns.max() >= vocab:
                raise ValueError("Bad previous vocabulary")
    # Keep only trainable logits, true-class scores and frozen partition.
    # Streaming prevents allocating positions x entire vocabulary in RAM.
    base = np.empty((len(x), len(columns)), dtype=np.float32)
    target = np.empty(len(y), dtype=np.float32)
    other = np.full(len(y), -np.inf, dtype=np.float32)
    maxother = other.copy()
    bestother = np.zeros(len(y), dtype=int)
    for start in range(0, vocab, 2048):
        weight = gguf.dequantize(w.data[start : start + 2048], w.tensor_type)
        full = x @ weight.T
        end = start + len(weight)
        mask = (y >= start) & (y < end)
        target[mask] = full[mask, y[mask] - start]
        selected = (columns >= start) & (columns < end)
        local = columns[selected] - start
        base[:, selected] = full[:, local]
        full[:, local] = -np.inf
        pick = full.argmax(axis=1)
        high = full[np.arange(len(y)), pick]
        update = high > maxother
        bestother[update] = pick[update] + start
        maxother[update] = high[update]
        np.subtract(full, high[:, None], out=full, where=np.isfinite(high[:, None]))
        np.exp(full, out=full)
        other = np.logaddexp(other, high + np.log(np.maximum(full.sum(axis=1), 1)))
    del full
    rows = np.arange(len(y))
    lookup = np.full(vocab, -1, dtype=int)
    lookup[columns] = np.arange(len(columns))
    index = lookup[y]
    real = index >= 0
    scale = np.float32(np.sqrt(np.mean(x[trainmask] ** 2)) * np.sqrt(dim))
    z = x / scale
    rank = 8
    a = np.random.default_rng(42).normal(0, 0.04, (dim, rank)).astype(np.float32)
    b = np.zeros((rank, len(columns)), dtype=np.float32)

    parent = None
    if previous:
        parent = hashlib.sha256(previous.read_bytes()).hexdigest()
        with np.load(previous, allow_pickle=False) as state:
            if str(state["model"]) != sha or not np.isin(state["columns"], columns).all():
                raise ValueError("Incompatible parent")
            a = state["A"] * (scale / state["scale"])
            b[:, lookup[state["columns"]]] = state["B"]

    def validation_loss(a, b):
        subset = tags == "validation"
        delta = z[subset] @ a @ b
        vals = base[subset] + delta
        norm = np.logaddexp(other[subset], logsumexp(vals, axis=1))
        truth = target[subset].copy()
        hit = real[subset]
        truth[hit] += delta[hit, index[subset][hit]]
        return float((norm - truth).mean())

    def evaluate(a, b, mask):
        add = z @ a @ b
        logits = base + add
        scores = target.copy()
        scores[real] += add[rows[real], index[real]]
        denom = np.logaddexp(other, logsumexp(logits, axis=1))
        pred = np.where(logits.max(axis=1) > maxother, columns[logits.argmax(axis=1)], bestother)
        return dict(
            nll=float(np.mean((denom - scores)[mask])), top1=int((pred[mask] == y[mask]).sum()), tokens=int(mask.sum())
        )

    snapshots = [(a.copy(), b.copy())]
    curve = []
    for step, stage in enumerate(stages[:2], 1):
        mask = np.isin(tags, stages[:step])
        u = z[mask]
        v = base[mask]
        ans = index[mask]
        active = np.unique(ans)
        m = [0, 0]
        s = [0, 0]
        best = None
        for epoch in range(1, 31):
            h = u @ a
            logits = v + h @ b
            denom = np.logaddexp(other[mask], logsumexp(logits, axis=1))
            grad = np.exp(logits - denom[:, None])
            grad[np.arange(len(ans)), ans] -= 1
            grad /= len(ans)
            gb = h.T @ grad
            gb[:, ~np.isin(np.arange(len(columns)), active)] = 0
            for j, (p, g) in enumerate([(a, u.T @ (grad @ b.T)), (b, gb)]):
                m[j] = 0.9 * m[j] + 0.1 * g
                s[j] = 0.999 * s[j] + 0.001 * g * g
                p -= 0.02 * (m[j] / (1 - 0.9**epoch)) / (np.sqrt(s[j] / (1 - 0.999**epoch)) + 1e-8)
            loss = validation_loss(a, b)
            if not np.isfinite(loss):
                raise ValueError("nonfinite validation")
            if best is None or loss < best[0]:
                best = (loss, epoch, a.copy(), b.copy())
        loss, epoch, a, b = best
        curve.append(dict(block=step, epoch=epoch, validation_loss=loss))
        path = dest / f"lesson-{step}.npz"
        np.savez(path, A=a, B=b, scale=scale, columns=columns, model=sha, source=source)
        snapshots.append((a.copy(), b.copy()))
    selected = min(range(3), key=lambda j: evaluate(*snapshots[j], tags == "validation")["nll"])
    report = dict(
        parent=parent,
        scope="answer_token_teacher_forcing_only",
        model=sha,
        source=source,
        rank=rank,
        vocabulary=vocab,
        head=w.name,
        trained_rows=len(columns),
        epochs_per_block=30,
        seed=42,
        selected=selected,
        curve=curve,
        checkpoints=[],
    )
    for i, pair in enumerate(snapshots):
        record = {tag: evaluate(*pair, tags == tag) for tag in stages}
        if i:
            path = dest / f"lesson-{i}.npz"
            record["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            with np.load(path, allow_pickle=False) as adapter:
                assert np.allclose(
                    apply_head(np.zeros(vocab), x[0], adapter, sha)[columns], z[0] @ pair[0] @ pair[1], atol=1e-5
                )
        report["checkpoints"].append(record)
        print(i, record["validation"], record["test"], flush=True)
    (dest / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    train(*map(Path, sys.argv[1:]))
