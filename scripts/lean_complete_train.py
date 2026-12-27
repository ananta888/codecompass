"""One calibrated, then one all-data, rank-eight output adapter per frozen GGUF.

CPU batches use the full softmax. The only trainable corrections affect the 2,048
most common training targets plus the parent vocabulary. Do not mix hidden states.
"""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_complete_corpus import ROOT, load, samples, validate  # noqa: E402


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fit(name, model, old, work, cache):
    import gguf
    import numpy as np
    from scipy.special import logsumexp

    from scripts.lean_thousand import rows as pack

    start = time.perf_counter()
    docs = ROOT / "docs"
    rows = load(docs)
    validate(rows)
    groups = {r["i"]: {"train": 0, "validation": 1, "test": 2}[r["stage"]] for r in rows}
    parent = old / f"{name}-schoolhead25" / ("lesson-1.npz" if name == "qwen" else "lesson-2.npz")
    identity = sha(model)
    with np.load(parent, allow_pickle=False) as p:
        if str(p["model"]) != identity:
            raise ValueError("wrong parent")
        ac, bc, cols0 = p["A"] / p["scale"], p["B"], p["columns"]
    out = cache / f"{name}-complete"
    out.mkdir(exist_ok=True)
    specs = []
    for j in range(59):
        data = cache / f"data{j}.jsonl"
        if samples(rows[j * 100 : 100 * (j + 1)]) != data.read_text():
            raise ValueError(("data drift", j))
        specs.append((cache / f"{name}-{j}.npz", data, True))
    from scripts.lean_card_check import rows as pack200
    from scripts.lean_thousand import cards_from

    more = cards_from(docs)
    for j, body in pack200(json.loads((docs / "lean-cards.json").read_text())):
        path = old / f"data26{j}.jsonl"
        if body != path.read_text():
            raise ValueError("200 changed")
        specs.append((old / f"{name}-states26{j}.npz", path, False))
    for j in range(8):
        path = work / f"data27{j}.jsonl"
        if pack(more[j * 125 : (j + 1) * 125]) != path.read_text():
            raise ValueError("1000 changed")
        specs.append((work / f"{name}-s{j}.npz", path, False))
    specs.append((old / f"{name}-school25.npz", old / "school25.jsonl", False))

    def read(j):
        file, data, new = specs[j]
        with np.load(file, allow_pickle=False) as d:
            if str(d["model"]) != identity or str(d["source"]) != sha(data):
                raise ValueError(("cache", file))
            x, y, tags, ids = [d[k] for k in ("x", "y", "groups", "ids")]
        expected = {(r["i"], r["split"]) for r in map(json.loads, data.read_text().splitlines())}
        if set(zip(ids, tags)) != expected:
            raise ValueError(("source IDs", j))
        if new:
            return x, y, np.array([groups[i] for i in ids]), ids
        take = np.isin(tags, ["train1", "train2"])
        return x[take], y[take], np.zeros(int(take.sum()), dtype=int), ids[take]

    counts = Counter()
    n = 0
    mass = 0.0
    totals = Counter()
    for j in range(len(specs)):
        x, y, g, _ = read(j)
        totals.update(map(int, g))
        mask = g == 0
        counts.update(map(int, y[mask]))
        mass += float(np.sum(x[mask] ** 2, dtype=np.float64))
        n += int(mask.sum())
    cols = np.union1d(cols0, [c for c, _ in counts.most_common(2048)])
    scale = np.float32(np.sqrt(mass / n))
    a = ac * scale
    b = np.zeros((8, len(cols)), dtype=np.float32)
    b[:, np.searchsorted(cols, cols0)] = bc
    reader = gguf.GGUFReader(model)
    tensors = {t.name: t for t in reader.tensors}
    w = tensors.get("output.weight", tensors["token_embd.weight"])
    dim, vocab = map(int, w.shape)
    lut = np.full(vocab, -1, dtype=int)
    lut[cols] = np.arange(len(cols))
    stamp = hashlib.sha256(
        json.dumps([identity, sha(parent), [sha(f) for _, f, _ in specs], groups, cols.tolist()]).encode()
    ).hexdigest()

    def scratch(j):
        return out / f"{stamp}.{j}.npz"

    weightfile = out / "matrix.tmp"
    matrix = np.memmap(weightfile, mode="w+", dtype="float32", shape=(vocab, dim))
    for i in range(0, vocab, 4096):
        matrix[i : i + 4096] = gguf.dequantize(w.data[i : i + 4096], w.tensor_type)
    matrix.flush()
    for j in range(len(specs)):
        if scratch(j).exists():
            continue
        x, y, g, _ = read(j)
        base = np.empty((len(x), len(cols)), dtype=np.float16)
        ref = np.empty((len(x), 4), dtype=np.float32)
        for k in range(0, len(x), 384):
            s = slice(k, k + 384)
            full = x[s] @ matrix.T
            base[s] = full[:, cols]
            ref[s, 0] = full[np.arange(len(full)), y[s]]
            full[:, cols] = -np.inf
            ref[s, 1] = full.max(axis=1)
            ref[s, 3] = full.argmax(axis=1)
            full -= ref[s, 1, None]
            np.exp(full, out=full)
            ref[s, 2] = np.log(full.sum(axis=1)) + ref[s, 1]
            del full
        if not np.isfinite(base).all() or not np.isfinite(ref).all():
            raise ValueError("invalid logits")
        # Preserve fp32 throughout held-out evaluation.
        test = np.where(g != 0)[0]
        exact = x[test] @ np.asarray(matrix[cols]).T if len(test) else np.empty((0, len(cols)), dtype=np.float32)
        tmp = out / "part.npz"
        np.savez(tmp, base=base, ref=ref, exact=exact)
        tmp.replace(scratch(j))
        print("project", j, round(time.perf_counter() - start, 2), flush=True)
    del matrix
    weightfile.unlink()
    ready = time.perf_counter()
    rng = np.random.default_rng(42)

    def batches(part):
        order = range(len(specs))
        if part in (0, 3):
            order = rng.permutation(len(specs))
        for j in order:
            if part in (1, 2) and (
                j >= 59 or not any(groups[i] == part for i in range(1201 + j * 100, min(7078, 1301 + j * 100)))
            ):
                continue
            x, y, g, ids = read(j)
            ix = np.where(g == part)[0] if part != 3 else np.arange(len(g))
            if not len(ix):
                continue
            if part in (0, 3):
                rng.shuffle(ix)
            with np.load(scratch(j), allow_pickle=False) as d:
                ref = d["ref"]
                base = d["base"].astype(np.float32)
                base[g != 0] = d["exact"]
            for k in range(0, len(ix), 256):
                t = ix[k : k + 256]
                yield x[t] / scale, y[t], base[t], ref[t], ids[t]

    def evaluate(part):
        hits = 0
        loss = 0.0
        size = 0
        seq = {}
        first = 0
        for z, y, base, ref, ids in batches(part):
            idx = lut[y]
            logits = base + z @ a @ b
            truth = ref[:, 0].copy()
            mask = idx >= 0
            truth[mask] = logits[mask, idx[mask]]
            pred = np.where(logits.max(axis=1) > ref[:, 1], cols[logits.argmax(axis=1)], ref[:, 3])
            for i, correct in zip(ids, pred == y):
                if int(i) not in seq:
                    first += int(correct)
                seq[int(i)] = bool(correct) and seq.get(int(i), True)
            loss += float((np.logaddexp(ref[:, 2], logsumexp(logits, axis=1)) - truth).sum())
            hits += int((pred == y).sum())
            size += len(ids)
        if size != totals[part] or len(seq) != sum(v == part for v in groups.values()):
            raise ValueError("missing evaluation")
        return dict(tokens=size, top1=hits, nll=loss / size, first=first, exact=sum(seq.values()), statements=len(seq))

    def save(tag):
        target = out / (tag + ".npz")
        np.savez(target, A=a, B=b, scale=scale, columns=cols, model=identity, source=stamp)
        return sha(target)

    def optimize(part, epochs):
        m = [0, 0]
        v = [0, 0]
        step = 0
        for epoch in range(epochs):
            used = 0
            for z, y, base, ref, _ in batches(part):
                used += len(y)
                step += 1
                h = z @ a
                logits = base + h @ b
                grad = np.exp(logits - np.logaddexp(ref[:, 2], logsumexp(logits, axis=1))[:, None])
                idx = lut[y]
                mask = idx >= 0
                grad[mask, idx[mask]] -= 1
                grad /= len(y)
                for i, (par, g) in enumerate([(a, z.T @ (grad @ b.T)), (b, h.T @ grad)]):
                    m[i] = 0.9 * m[i] + 0.1 * g
                    v[i] = 0.999 * v[i] + 0.001 * g * g
                    par -= 0.0007 * (m[i] / (1 - 0.9**step)) / (np.sqrt(v[i] / (1 - 0.999**step)) + 1e-8)
            if (
                used != (totals[0] if part == 0 else sum(totals.values()))
                or not np.isfinite(a).all()
                or not np.isfinite(b).all()
            ):
                raise ValueError("epoch incomplete")
            print("epoch", part, epoch, used, flush=True)
            yield epoch + 1

    initial = a.copy(), b.copy()
    curve = [evaluate(1)]
    best = None
    for epoch in optimize(0, 3):
        val = evaluate(1)
        curve.append(val)
        if best is None or val["nll"] < best[0]:
            best = val["nll"], epoch, a.copy(), b.copy()
    trained = time.perf_counter()
    a, b = initial
    before = evaluate(2)
    a, b = best[2:]
    after = evaluate(2)
    candidate = save("heldout")
    evaluated = time.perf_counter()
    report = dict(
        model=identity,
        parent=sha(parent),
        scope="teacher_forcing",
        source=stamp,
        columns=len(cols),
        rank=8,
        validation=curve,
        chosen=best[1],
        before=before,
        after=after,
        heldout_sha=candidate,
        projection_s=ready - start,
        fit_s=trained - ready,
        test_s=evaluated - trained,
    )
    (out / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n")
    a, b = initial
    list(optimize(3, best[1]))
    report["after_exposure"] = evaluate(2)
    report.update(
        all_sha=save("all"),
        all_train_s=time.perf_counter() - evaluated,
        all_tokens=sum(totals.values()),
        all_statements=7088,
    )
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    for j in range(len(specs)):
        scratch(j).unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=["qwen", "dory"])
    for k in ("model", "old", "work", "cache"):
        parser.add_argument(k, type=Path)
    fit(**vars(parser.parse_args()))
