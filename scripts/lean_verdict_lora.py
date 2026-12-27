"""One fixed offline CPU Qwen3 verifier trial. No implicit training or deployment."""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_local import chatml
from codecompass_slice.lean_role_traces import fingerprint
from scripts.lean_blind_controls import LABELS, prepare
from scripts.lean_verdict_training import generated, paired

MODEL = "Qwen/Qwen3-0.6B"
REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"
DIGESTS = {
    "model.safetensors": "f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b",
    "config.json": "660db3b73d788119c04535e48cf9be5f55bc3100841a718637ae695b442f27dd",
    "tokenizer.json": "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4",
    "tokenizer_config.json": "d5d09f07b48c3086c508b30d1c9114bd1189145b74e982a265350c923acd8101",
    "merges.txt": "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5",
    "vocab.json": "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910",
    "generation_config.json": "2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2",
}
PLAN = dict(
    model=MODEL,
    revision=REVISION,
    hashes=DIGESTS,
    role="verifier",
    scope="lexical_source_only",
    seed=42,
    device="cpu",
    dtype="bfloat16",
    frozen_batch=4,
    max_tokens=2048,
    train_rows=48,
    validation_rows=12,
    heldout_rows=36,
    optimizer="AdamW",
    weight_decay=0.0,
    learning_rate=0.00075,
    clip=1.0,
    steps=60,
    batch=48,
    rank=8,
    alpha=16,
    layer=27,
    targets=["o_proj"],
    dropout=0.0,
    loss="three allowed next-token logits, cross entropy",
    selection="lowest validation loss steps 1..60, earliest tie",
    evaluation="base and reloaded adapter on identical frozen features after checkpoint selection",
    gate="paired fewer_false_negatives_without_tradeoff and no increase in total errors",
    temperature=0,
    labels=LABELS,
    deployment=False,
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_model(base):
    if base.is_symlink() or not base.is_dir():
        raise ValueError("Expected a local model directory")
    for name, digest in DIGESTS.items():
        path = base / name
        if not path.is_file() or path.is_symlink() or sha(path) != digest:
            raise ValueError(f"Wrong Qwen3 base file {name}")
    if any(p.name not in {*DIGESTS, "LICENSE", "README.md", ".gitattributes"} for p in base.iterdir()):
        raise ValueError("Use a clean pinned local model directory")


def fixtures(root):
    meta = json.loads((root / "manifest.json").read_text())
    if meta["scope"] != "synthetic_literal_comparison_only" or meta["schema"] != "codecompass.role_sft.v1":
        raise ValueError("Wrong dataset")
    out = {}
    for split, n, seed in [("train", 16, 17), ("validation", 4, 42)]:
        rel = "verifier/" + split + ".jsonl"
        expected = [
            dict(messages=prompt + [dict(role="assistant", content=gold)])
            for _, who, gold, prompt in prepare(generated(seed, n), seed)
            if who == "verifier"
        ]
        path = root / rel
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        if rows != expected or meta["files"][rel] != dict(rows=len(rows), sha256=sha(path)):
            raise ValueError("Expected pinned synthetic verifier split")
        out[split] = [(i, "verifier", r["messages"][2]["content"], r["messages"][:2]) for i, r in enumerate(rows)]
    return out


def heldout(report, seen):
    rows = [row for row in prepare(report, PLAN["seed"]) if row[1] == "verifier"]
    if (
        len(rows) != 36
        or len({i for i, *_ in rows}) != 12
        or len({(i, g) for i, _, g, _ in rows}) != 36
        or any(fingerprint(prompt) in seen for _, _, _, prompt in rows)
    ):
        raise ValueError("Expected 12 held-out verifier triples without training overlap")
    return rows


def encode(tokenizer, rows):
    ids = [tokenizer.encode(chatml(m), add_special_tokens=False) for _, _, _, m in rows]
    if not ids or not all(0 < len(x) <= PLAN["max_tokens"] for x in ids):
        raise ValueError("Refuse to truncate a control prompt")
    return ids


def freeze(torch, base, ids, pad):
    """Cache only the final position, before the sole adapted projection and its residual add."""
    layer = base.model.layers[-1]
    chunks = []
    with torch.no_grad():
        for start in range(0, len(ids), PLAN["frozen_batch"]):
            batch = ids[start : start + PLAN["frozen_batch"]]
            width = max(map(len, batch))
            x = torch.tensor([row + [pad] * (width - len(row)) for row in batch])
            lengths = torch.tensor(list(map(len, batch)))
            mask = (torch.arange(width)[None, :] < lengths[:, None]).long()
            pick = (torch.arange(len(batch)), lengths - 1)
            saved = []

            def collect(module, inputs):
                saved.append(inputs[0][pick].clone())

            hooks = [m.register_forward_pre_hook(collect) for m in (layer, layer.self_attn.o_proj)]
            try:
                ref = base.model(input_ids=x, attention_mask=mask, use_cache=False).last_hidden_state[pick]
            finally:
                for hook in hooks:
                    hook.remove()
            residual, attention = saved
            chunks.append((residual, attention, ref))
    return tuple(torch.cat(tensors) for tensors in zip(*chunks, strict=True))


def logits(torch, base, cache, head, check=False):
    layer = base.model.layers[-1]
    residual, attention, ref = cache
    h = residual + layer.self_attn.o_proj(attention)
    h = base.model.norm(h + layer.mlp(layer.post_attention_layernorm(h)))
    if check and not torch.allclose(h, ref, rtol=0.025, atol=0.04):
        raise RuntimeError("Frozen replay differs from full forward pass")
    return torch.nn.functional.linear(h.float(), head)


def evaluate(rows, ids, votes, revision):
    calls = [
        dict(
            i=i,
            role=who,
            gold=g,
            vote=str(vote),
            prompt_sha256=fingerprint(m),
            tokens_evaluated=len(tokens),
            tokens_predicted=1,
        )
        for (i, who, g, m), tokens, vote in zip(rows, ids, votes, strict=True)
    ]
    return dict(model=MODEL, labels=LABELS, temperature=0, scope=PLAN["scope"], revision=revision, calls=calls)


def run(base, dataset, claims, output):
    base_path = base
    started = time.monotonic()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    verify_model(base_path)
    splits = fixtures(dataset)
    plan = dict(
        PLAN, dataset_sha256={s: sha(dataset / "verifier" / (s + ".jsonl")) for s in splits}, claims_sha256=sha(claims)
    )
    output.mkdir(mode=0o700)

    def write(name, data):
        (output / name).write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")

    write("plan.json", plan)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    import peft
    import torch
    import transformers
    from peft import LoraConfig, get_peft_model, get_peft_model_state_dict, set_peft_model_state_dict
    from safetensors.torch import load_file
    from transformers import AutoTokenizer, Qwen3ForCausalLM

    torch.manual_seed(PLAN["seed"])
    tokenizer = AutoTokenizer.from_pretrained(base_path, local_files_only=True, trust_remote_code=False)
    digits = [tokenizer.encode(d, add_special_tokens=False) for d in LABELS]
    if digits != [[15], [16], [17]]:
        raise ValueError("Unexpected tokenizer")
    base = Qwen3ForCausalLM.from_pretrained(
        base_path, local_files_only=True, use_safetensors=True, dtype=torch.bfloat16, attn_implementation="sdpa"
    )
    base.config.use_cache = False
    base.requires_grad_(False)
    base.eval()
    if len(base.model.layers) != PLAN["layer"] + 1:
        raise ValueError("Wrong layer count")
    head = base.lm_head.weight[[d[0] for d in digits]].detach().float()
    cache = {}
    gold = {}
    for split, rows in splits.items():
        cache[split] = freeze(torch, base, encode(tokenizer, rows), tokenizer.pad_token_id)
        gold[split] = torch.tensor([int(row[2]) for row in rows])
        logits(torch, base, cache[split], head, check=True)
    config = LoraConfig(
        task_type="CAUSAL_LM",
        r=PLAN["rank"],
        lora_alpha=PLAN["alpha"],
        target_modules=PLAN["targets"],
        layers_to_transform=[PLAN["layer"]],
        lora_dropout=0,
        bias="none",
    )
    model = get_peft_model(base, config)
    params = [p for p in model.parameters() if p.requires_grad]
    if len(params) != 2:
        raise RuntimeError("Expected one LoRA projection")
    optimizer = torch.optim.AdamW(params, lr=PLAN["learning_rate"], weight_decay=PLAN["weight_decay"])
    curve = []
    best = None

    def loss(split):
        return torch.nn.functional.cross_entropy(logits(torch, base, cache[split], head), gold[split])

    for step in range(1, PLAN["steps"] + 1):
        model.train()
        optimizer.zero_grad(set_to_none=True)
        objective = loss("train")
        objective.backward()
        torch.nn.utils.clip_grad_norm_(params, PLAN["clip"], error_if_nonfinite=True)
        optimizer.step()
        model.eval()
        with torch.no_grad():
            validation = loss("validation").item()
        curve.append(dict(step=step, train=objective.item(), validation=validation))
        if best is None or validation < best["validation"]:
            best = curve[-1]
            state = {k: v.detach().clone() for k, v in get_peft_model_state_dict(model).items()}
    set_peft_model_state_dict(model, state)
    model.peft_config["default"].base_model_name_or_path = MODEL
    model.peft_config["default"].revision = REVISION
    model.save_pretrained(output / "adapter", safe_serialization=True, save_embedding_layers=False)
    saved = output / "adapter/adapter_model.safetensors"
    saved_state = load_file(saved)
    if saved_state.keys() != state.keys() or any(not torch.equal(v, saved_state[k]) for k, v in state.items()):
        raise RuntimeError("Adapter save mismatch")
    set_peft_model_state_dict(model, saved_state)
    write("loss.json", curve)
    report = json.loads(claims.read_text())
    if sha(claims) != plan["claims_sha256"]:
        raise ValueError("Controls changed")
    rows = heldout(report, {fingerprint(r[3]) for split in splits.values() for r in split})
    ids = encode(tokenizer, rows)
    model.eval()
    with torch.no_grad():
        with model.disable_adapter():
            held = freeze(torch, base, ids, tokenizer.pad_token_id)
            before = logits(torch, base, held, head, check=True).argmax(-1).tolist()
        after = logits(torch, base, held, head).argmax(-1).tolist()
    a, b = [evaluate(rows, ids, votes, report["revision"]) for votes in (before, after)]
    result = paired(a, b)["verifier"]
    outcome = dict(
        schema="codecompass.lean_verdict_lora.v1",
        plan=plan,
        versions=dict(torch=torch.__version__, peft=peft.__version__, transformers=transformers.__version__),
        trainable_parameters=sum(p.numel() for p in params),
        best=best,
        adapter_sha256=sha(saved),
        curve=curve,
        baseline=a,
        adapted=b,
        paired=result,
        gate_passed=result["fewer_false_negatives_without_tradeoff"] and result["introduced"] <= result["fixed"],
        seconds=time.monotonic() - started,
    )
    write("report.json", outcome)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "dataset", "claims", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
