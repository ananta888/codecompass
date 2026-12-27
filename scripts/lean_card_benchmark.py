"""Time graph, Lean and an independent recomputation of selected answer logits."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.lean_card_check import ROOT, check, graph, rows, verify_lean  # noqa: E402
from scripts.lean_lesson_head import apply_head  # noqa: E402


def evaluation(model, cache, body, report_dir):
    import gguf
    import numpy as np
    from scipy.special import logsumexp

    stats = json.loads((report_dir / "report.json").read_text())
    with np.load(cache, allow_pickle=False) as data:
        if (
            hashlib.sha256(body.encode()).hexdigest() != stats["source"]
            or str(data["source"]) != stats["source"]
            or str(data["model"]) != stats["model"]
        ):
            raise ValueError("Mismatch in model or sample")
        idx = data["groups"] == "test"
        x = data["x"][idx]
        y = data["y"][idx]
        ids = data["ids"][idx]
    reader = gguf.GGUFReader(model)
    w = next(t for t in reader.tensors if t.name == stats["head"])
    logits = np.empty((len(x), int(w.shape[1])), dtype=np.float32)
    for a in range(0, logits.shape[1], 4096):
        weight = gguf.dequantize(w.data[a : a + 4096], w.tensor_type)
        logits[:, a : a + len(weight)] = x @ weight.T
    records = []
    for i in [0, 1, 2]:
        if i:
            path = report_dir / f"lesson-{i}.npz"
            if hashlib.sha256(path.read_bytes()).hexdigest() != stats["checkpoints"][i]["sha256"]:
                raise ValueError("adapter changed")
            with np.load(path, allow_pickle=False) as ada:
                scores = apply_head(logits, x, ada, stats["model"])
        else:
            path = next(
                p
                for p in report_dir.parent.glob("*schoolhead25/lesson-*.npz")
                if hashlib.sha256(p.read_bytes()).hexdigest() == stats["parent"]
            )
            with np.load(path, allow_pickle=False) as ada:
                scores = apply_head(logits, x, ada, stats["model"])
        correct = scores.argmax(axis=1) == y
        loss = logsumexp(scores, axis=1) - scores[np.arange(len(y)), y]
        ref = stats["checkpoints"][i]["test"]
        if int(correct.sum()) != ref["top1"] or abs(float(loss.mean()) - ref["nll"]) > 1e-4:
            raise ValueError("reported result not reproduced")
        records.append(
            dict(
                step=i,
                exact_sequences=sum(bool(correct[ids == key].all()) for key in set(ids)),
                questions=len(set(ids)),
                top1=int(correct.sum()),
                tokens=len(y),
                nll=float(loss.mean()),
            )
        )
    return dict(selected=stats["selected"], steps=records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["sources", "qwen", "dory"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--work", type=Path)
    args = parser.parse_args()
    docs = ROOT / "docs"
    start = time.perf_counter()
    cards = json.loads((docs / "lean-cards.json").read_text())
    if args.stage == "sources":
        report = dict(card_files=check(cards, docs))
        report.update(graph(cards, args.path))
        mid = time.perf_counter()
        report["example_axioms"] = verify_lean(docs)
        stop = time.perf_counter()
        if report != json.loads((docs / "lean-card-checks.json").read_text()):
            raise ValueError("source verification failed")
        print(json.dumps(dict(graph_s=mid - start, lean_s=stop - mid, all_s=stop - start)))
        return
    with args.path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    verified = time.perf_counter()
    results = []
    for j, body in rows(cards):
        sub = args.work / f"{args.stage}-head26{j}"
        if sha != json.loads((sub / "report.json").read_text())["model"]:
            raise ValueError("wrong model")
        results.append(evaluation(args.path, args.work / f"{args.stage}-states26{j}.npz", body, sub))
    print(
        json.dumps(
            dict(model=args.stage, hash_s=verified - start, score_s=time.perf_counter() - verified, results=results),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
