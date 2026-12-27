"""Offline Qwen3 adapter training from one reviewed role exported by lean_distill.

Optional dependencies: torch, transformers==4.57.6, peft==0.17.1.
Use a trusted local Hugging Face model directory containing safetensors.
"""

import argparse
import hashlib
import json
import math
import os
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_local import chatml
from codecompass_slice.lean_slots import ROLES


def encode_example(tokenizer, row, max_length):
    messages = row.get("messages") if isinstance(row, dict) else None
    if not isinstance(messages, list) or len(messages) != 3:
        raise ValueError("Expected three messages")
    for item, name in zip(messages, ("system", "user", "assistant"), strict=True):
        if not isinstance(item, dict) or item.get("role") != name:
            raise ValueError("Unexpected message role")
        text = item.get("content")
        if not isinstance(text, str) or not text.strip() or "<|" in text:
            raise ValueError("Invalid message text")
    # Use the same non-thinking prefix as inference. Never merge across the assistant boundary.
    prompt = tokenizer.encode(chatml(messages[:2]), add_special_tokens=False)
    answer = tokenizer.encode(messages[2]["content"], add_special_tokens=False)
    end = tokenizer.encode("<|im_end|>", add_special_tokens=False)
    if len(end) != 1 or end[0] == tokenizer.unk_token_id or not prompt or not answer:
        raise ValueError("Expected Qwen3 tokenizer with an im_end token")
    target = answer + end
    if len(prompt) + len(target) > max_length:
        raise ValueError("Example exceeds context limit, refusing to truncate the answer")
    return prompt + target, [-100] * len(prompt) + target


def dataset(root, role, tokenizer, max_length):
    if role not in ROLES:
        raise ValueError("Unknown role")
    path = root / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    splits, fingerprints, seen = {}, {}, set()
    for split in ("train", "validation"):
        name = f"{role}/{split}.jsonl"
        examples = []
        digest = hashlib.sha256()
        with (root / name).open("rb") as stream:
            while line := stream.readline(131073):
                if len(line) > 131072:
                    raise ValueError("Oversized training record")
                digest.update(line)
                ids, labels = encode_example(tokenizer, json.loads(line.decode()), max_length)
                key = tuple(ids[: labels.count(-100)])
                if key in seen:
                    raise ValueError("Repeated prompt or train/validation leakage")
                seen.add(key)
                examples.append((ids, labels))
        info = dict(rows=len(examples), sha256=digest.hexdigest())
        if manifest is not None and (
            manifest.get("schema") != "codecompass.role_sft.v1" or manifest.get("files", {}).get(name) != info
        ):
            raise ValueError("Distillation manifest mismatch")
        splits[split] = examples
        fingerprints[split] = info
    if not splits["train"]:
        raise ValueError("No reviewed training examples for this role")
    return splits, fingerprints


def train(args):
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    if not args.base.is_dir():
        raise ValueError("Expected a local HF model directory")
    if json.loads((args.base / "config.json").read_text(encoding="utf-8")).get("model_type") != "qwen3":
        raise ValueError("Expected a dense Qwen3 base model")
    if min(args.epochs, args.rank, args.max_length) < 1 or not 0 < args.lr <= 1:
        raise ValueError("Invalid training parameters")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoTokenizer, Qwen3ForCausalLM

    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    device = args.device if args.device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
    dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else torch.float32
    base = str(args.base.resolve())
    tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False)
    splits, files = dataset(args.dataset, args.role, tokenizer, args.max_length)
    model = Qwen3ForCausalLM.from_pretrained(base, use_safetensors=True, local_files_only=True, dtype=dtype)
    if any(len(ids) > model.config.max_position_embeddings for split in splits.values() for ids, _ in split):
        raise ValueError("Example exceeds model context")
    model.config.use_cache = False
    config = LoraConfig(
        task_type="CAUSAL_LM", r=args.rank, lora_alpha=2 * args.rank, target_modules=["q_proj", "v_proj"]
    )
    model = get_peft_model(model, config).to(device)
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=args.lr)

    def loss(ids, labels):
        # Compute logits only for the assistant tokens and end marker, shifted by one.
        start = labels.count(-100)
        x = torch.tensor([ids], device=device)
        y = torch.tensor(labels[start:], device=device)
        logits = model(input_ids=x, logits_to_keep=y.numel() + 1).logits[0, :-1]
        value = torch.nn.functional.cross_entropy(logits.float(), y)
        if not math.isfinite(value.item()):
            raise RuntimeError("Non-finite training or validation loss")
        return value, y.numel()

    history = []
    for epoch in range(args.epochs):
        metrics = dict(epoch=epoch + 1)
        rng.shuffle(splits["train"])
        for split, examples in splits.items():
            training = split == "train"
            model.train(training)
            total = count = 0
            with torch.set_grad_enabled(training):
                for ids, labels in examples:
                    if training:
                        optimizer.zero_grad(set_to_none=True)
                    value, n = loss(ids, labels)
                    if training:
                        value.backward()
                        torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
                        optimizer.step()
                    total += value.item() * n
                    count += n
            metrics[split + "_loss"] = total / count if count else None
        history.append(metrics)
    report = dict(
        schema="codecompass.role_lora.v1",
        role=args.role,
        files=files,
        history=history,
        seed=args.seed,
        rank=args.rank,
        lr=args.lr,
        device=device,
        trainable_parameters=sum(p.numel() for p in params),
    )
    args.output.mkdir(mode=0o700)
    model.save_pretrained(str(args.output), safe_serialization=True, save_embedding_layers=False)
    (args.output / "training.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("base", "dataset", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument("--max-length", type=int, default=3072)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--lr", type=float, default=0.0002)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    try:
        print(json.dumps(train(parser.parse_args())))
    except (OSError, ValueError, ImportError, RuntimeError) as error:
        parser.error(str(error))
