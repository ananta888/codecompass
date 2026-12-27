"""One shared rank-eight output update over all German lessons in two card cohorts."""

import hashlib
import json
import sys
import time
from pathlib import Path


def fit(model, old, work, name):
    import gguf
    import numpy as np
    from scipy.special import logsumexp

    start = time.perf_counter()
    with model.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    sources = []
    files = []
    parent = old / f"{name}-schoolhead25" / ("lesson-1.npz" if name == "qwen" else "lesson-2.npz")
    out = work / f"{name}-joint"
    out.mkdir(exist_ok=False)
    sampleids = set()
    with np.load(parent, allow_pickle=False) as p:
        if str(p["model"]) != sha:
            raise ValueError("foreign parent")
        cols = p["columns"]
        a = p["A"] / p["scale"]
        pb = p["B"]
    for batch in range(12):
        data = old / f"data26{batch}.jsonl" if batch < 4 else work / f"data27{batch - 4}.jsonl"
        cache = old / f"{name}-states26{batch}.npz" if batch < 4 else work / f"{name}-s{batch - 4}.npz"
        rows = [json.loads(line) for line in data.read_text().splitlines()]
        with np.load(cache, allow_pickle=False) as d:
            digest = hashlib.sha256(data.read_bytes()).hexdigest()
            if str(d["model"]) != sha or str(d["source"]) != digest:
                raise ValueError("cache mismatch")
            ids = d["ids"]
            tags = d["groups"]
            expected = {r["i"]: r["split"] for r in rows}
            if (
                len(expected) != len(rows)
                or set(ids) != set(expected)
                or any(expected[i] != tag for i, tag in set(zip(ids, tags)))
            ):
                raise ValueError("wrong split")
            mask = np.isin(tags, ["train1", "train2"])
            keys = set(ids[mask])
            if keys & sampleids:
                raise ValueError("repeated training card")
            sampleids.update(keys)
            cols = np.union1d(cols, d["y"][mask])
            sources.append(digest)
            files.append(cache)
    if sampleids != set(range(1, 1201)):
        raise ValueError("incomplete training")
    source = hashlib.sha256(json.dumps(sources).encode()).hexdigest()
    reader = gguf.GGUFReader(model)
    tensors = {t.name: t for t in reader.tensors}
    w = tensors.get("output.weight", tensors["token_embd.weight"])
    dim, vocab = map(int, w.shape)
    lookup = np.full(vocab, -1, dtype=int)
    lookup[cols] = np.arange(len(cols))
    b = np.zeros((8, len(cols)), dtype=np.float32)
    with np.load(parent, allow_pickle=False) as p:
        b[:, lookup[p["columns"]]] = pb
    # Retain exactly the normalizing mass and best score outside the updated columns.
    matrix = np.memmap(out / "weight.tmp", mode="w+", dtype="float32", shape=(vocab, dim))
    for k in range(0, vocab, 4096):
        matrix[k : k + 4096] = gguf.dequantize(w.data[k : k + 4096], w.tensor_type)
    matrix.flush()
    n = 0
    norm = 0.0
    shards = []
    for j, path in enumerate(files):
        with np.load(path, allow_pickle=False) as d:
            x, y, tags, ids = (d[k] for k in ["x", "y", "groups", "ids"])
        idx = lookup[y]
        groups = np.select([tags == "validation", tags == "test"], [1, 2], default=0)
        norm += float(np.sum(x[groups == 0] ** 2, dtype=np.float64))
        n += int((groups == 0).sum())
        base = np.empty((len(x), len(cols)), dtype=np.float32)
        other = np.empty((len(x), 3), dtype=np.float32)
        for k in range(0, len(x), 128):
            s = slice(k, k + 128)
            full = x[s] @ matrix.T
            base[s] = full[:, cols]
            other[s, 0] = full[np.arange(len(full)), y[s]]
            full[:, cols] = -np.inf
            other[s, 1] = full.max(axis=1)
            full -= other[s, 1, None]
            np.exp(full, out=full)
            other[s, 2] = np.log(full.sum(axis=1)) + other[s, 1]
            del full
        shard = out / f"{j}.npz"
        np.savez(shard, x=x, idx=idx, groups=groups, base=base, other=other, ids=ids)
        shards.append(shard)
        print(name, j, "full vocabulary", time.perf_counter() - start, flush=True)
    del matrix
    (out / "weight.tmp").unlink()
    scale = np.float32(np.sqrt(norm / n))
    a *= scale
    rng = np.random.default_rng(42)

    def batches(order, part):
        for j in order:
            with np.load(shards[j], allow_pickle=False) as d:
                take = np.where(d["groups"] == part)[0]
                if not part:
                    rng.shuffle(take)
                z, idx, base, other, ids = [d[k][take] for k in ["x", "idx", "base", "other", "ids"]]
            z /= scale
            for k in range(0, len(z), 256):
                s = slice(k, k + 256)
                yield int(j), z[s], idx[s], base[s], other[s], ids[s]

    def evaluate(part):
        metrics = []
        for j, z, idx, base, other, ids in batches(range(12), part):
            delta = z @ a @ b
            v = base + delta
            truth = other[:, 0].copy()
            mask = idx >= 0
            truth[mask] += delta[mask, idx[mask]]
            loss = np.logaddexp(other[:, 2], logsumexp(v, axis=1)) - truth
            # Outside the trained columns compare the true score with the frozen maximum.
            hits = np.where(
                mask,
                (v.argmax(axis=1) == idx) & (v.max(axis=1) > other[:, 1]),
                (truth == other[:, 1]) & (truth >= v.max(axis=1)),
            )
            metrics.append(dict(block=j, tokens=len(idx), top1=int(hits.sum()), loss=float(loss.sum())))
        count = sum(r["tokens"] for r in metrics)
        return dict(
            nll=sum(r["loss"] for r in metrics) / count,
            top1=sum(r["top1"] for r in metrics),
            tokens=count,
            blocks=metrics,
        )

    cached = time.perf_counter()
    curve = [evaluate(1)["nll"]]
    initial = (a.copy(), b.copy())
    best = None
    m = [0, 0]
    v = [0, 0]
    step = 0
    for epoch in range(1, 5):
        used = 0
        for _, z, idx, base, other, _ in batches(rng.permutation(12), 0):
            step += 1
            used += len(idx)
            h = z @ a
            logits = base + h @ b
            grad = np.exp(logits - np.logaddexp(other[:, 2], logsumexp(logits, axis=1))[:, None])
            grad[np.arange(len(idx)), idx] -= 1
            grad /= len(idx)
            for i, (par, g) in enumerate([(a, z.T @ (grad @ b.T)), (b, h.T @ grad)]):
                m[i] = 0.9 * m[i] + 0.1 * g
                v[i] = 0.999 * v[i] + 0.001 * g * g
                par -= 0.002 * (m[i] / (1 - 0.9**step)) / (np.sqrt(v[i] / (1 - 0.999**step)) + 1e-8)
        if used != n:
            raise ValueError("incomplete epoch")
        score = evaluate(1)["nll"]
        if not np.isfinite(score):
            raise ValueError("invalid score")
        curve.append(score)
        if best is None or score < best[0]:
            best = (score, epoch, a.copy(), b.copy())
        print(name, epoch, score, flush=True)
    trained = time.perf_counter()
    a, b = initial
    before = evaluate(2)
    _, epoch, a, b = best
    after = evaluate(2)
    adapter = out / "joint.npz"
    np.savez(adapter, A=a, B=b, columns=cols, model=sha, scale=scale, source=source)
    report = dict(
        model=sha,
        parent=hashlib.sha256(parent.read_bytes()).hexdigest(),
        sources=sources,
        sha256=hashlib.sha256(adapter.read_bytes()).hexdigest(),
        training_cards=len(sampleids),
        tokens_per_epoch=n,
        validation_nll=curve,
        epoch=epoch,
        beats_parent_validation=curve[epoch] < curve[0],
        before=before,
        after=after,
        cache_s=cached - start,
        fit_s=trained - cached,
        test_s=time.perf_counter() - trained,
    )
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for s in shards:
        s.unlink()


if __name__ == "__main__":
    fit(*map(Path, sys.argv[1:4]), sys.argv[4])
