"""Optional upstream TinyStories codec adapter. No remote downloads or executable model output."""

import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

REVISION = "d1acbf2acbac25a790b6c178a9aad1a7e32580a4"
WEIGHTS = {
    "bpe_merges_8192.pickle": "0d4cab13f2e7b684b75eaa290a52e596ba87744ef13d943cf3a50a5a8e080ec1",
    "bpe_vocab_8192.pickle": "fb176b4c68108e4b5ef61b9ff2af3731600124e3e160970a6bd78cd0a5d3ff6c",
    "tokenizer.pt": "85ce688e0161f6e1a785d549e57d8da65ea67a40543a8fc7a67934b68550eac5",
}
LEVELS = [1, 8, 16, 24, 32, 40, 52, 64, 76, 92, 108, 128]


def _codes(root, texts):
    # This process is isolated from the main CLI and only imports a host-selected checkout.
    folder = root / "artifacts/tinystories"
    for filename, digest in WEIGHTS.items():
        with (folder / filename).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Unexpected checkpoint digest: {filename}")
    sys.path.insert(0, str(root))
    import torch
    from omegaconf import OmegaConf
    from tokenization.vqvae_tokenizer import VQVAETokenizer

    torch.set_num_threads(3)
    cfg = OmegaConf.load(root / "config/eval/tinystories.yaml").tokenizer
    cfg.vqvae.checkpoint_path = str(folder / "tokenizer.pt")
    cfg.pre_tokenizer.vocab_file_path = str(folder / "bpe_vocab_8192.pickle")
    cfg.pre_tokenizer.merges_file_path = str(folder / "bpe_merges_8192.pickle")
    tokenizer = VQVAETokenizer.from_config(cfg)
    tokenizer.vqvae.eval()
    if list(tokenizer.vqvae.vq.levels) != LEVELS:
        raise ValueError("Unexpected NCM code levels")
    result = []
    with torch.inference_mode():
        for text in texts:
            tokens = tokenizer.pre_tokenizer.encode(text)[:128]
            row = tokenizer.encode_pre_tokenized(tokens)
            if len(row) != sum(LEVELS):
                raise ValueError("Unexpected code length")
            offset = 0
            counts = Counter()
            for level, n in enumerate(LEVELS):
                count = max(1, (len(tokens) * n + 127) // 128)
                counts.update((level, c) for c in row[offset : offset + count])
                offset += n
            result.append(counts)
    return result


def _worker(root, batch):
    texts = list(dict.fromkeys(t for group in batch for t in group))
    vectors = dict(zip(texts, _codes(root, texts), strict=True))

    def score(a, b):
        x, y = vectors[a], vectors[b]
        return round(sum((x & y).values()) / sum((x | y).values()), 8)

    return [[score(row[0], x) for x in row[1:]] for row in batch]


def _infer(batch):
    root = os.environ.get("CODECOMPASS_NCM_ROOT")
    if not root:
        raise ValueError("Set CODECOMPASS_NCM_ROOT to a trusted HazyResearch/ncm checkout")
    python = os.getenv("CODECOMPASS_NCM_PYTHON", sys.executable)
    r = subprocess.run(
        [python, "-I", str(Path(__file__).resolve()), str(Path(root).resolve())],
        input=json.dumps(batch),
        text=True,
        capture_output=True,
        timeout=180,
    )
    if r.returncode:
        raise RuntimeError(
            "NCM codec failed. Check the trusted checkout, pinned assets and Python environment. " + r.stderr[-260:]
        )
    return json.loads(r.stdout)


def plans(replies, mode):
    from .lean_recursive import hierarchy

    if mode not in {"native", "original", "auto"}:
        raise ValueError("Unsupported NCM mode")
    results = []
    work = []
    for idx, reply in enumerate(replies):
        graph = reply.get("lean_chain")
        result = dict(requested=mode, selected="native", reason="explicit", priorities={})
        results.append(result)
        if mode == "native":
            continue
        if (
            not graph
            or graph["warnings"]
            or set(reply["warnings"]) & {"ambiguous_symbol", "legacy_index_reindex", "source_changed_reindex"}
        ):
            raise ValueError("NCM requires current unambiguous Lean evidence")
        if mode == "auto" and (graph["nodes"][0]["direct"] or len(graph["order"]) < 3):
            result["reason"] = "direct_or_small"
            continue
        items = [hierarchy(n) for n in graph["nodes"] if n["number"] in graph["order"][0:-1]]
        fields = [(n["number"], j, t) for n in items for j, t in enumerate(n["facets"])]
        work.append((idx, fields, [reply["question"]] + [v for _, _, v in fields]))
    if not work:
        return results
    try:
        scores = _infer([w[2] for w in work])
        if len(scores) != len(work):
            raise ValueError("Invalid NCM response")
        for (idx, fields, _), values in zip(work, scores, strict=True):
            table = {}
            for (num, j, _), score in zip(fields, values, strict=True):
                if not 0 <= score <= 1:
                    raise ValueError("Invalid code overlap")
                table.setdefault(str(num), []).append(score)
            results[idx].update(
                selected="original",
                reason="codec_ready",
                priorities=table,
                revision=REVISION,
                levels=LEVELS,
                checkpoint=WEIGHTS["tokenizer.pt"],
            )
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        if mode == "original":
            raise RuntimeError(str(exc)) from exc
        for idx, _, _ in work:
            results[idx].update(selected="native", reason="codec_unavailable", priorities={})
    return results


if __name__ == "__main__":
    from contextlib import redirect_stdout

    with redirect_stdout(sys.stderr):
        result = _worker(Path(sys.argv[1]), json.load(sys.stdin))
    print(json.dumps(result))
