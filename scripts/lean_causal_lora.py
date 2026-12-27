"""Opt-in local causal LoRA over every Lean source token. No downloads or checkpoint code."""

import argparse
import hashlib
import json
import math
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.lean_domains import DOMAINS, domain  # noqa: E402

TYPES = {"qwen3": "Qwen3ForCausalLM", "dory2": "Dory2ForCausalLM"}
ROLES = ("planner", "creator", "critic", "verifier", "finalizer")


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def file_hash(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular files required")
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory(root):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("source directory required")
    rows = []

    def visit(folder):
        # iterdir propagates permission failures instead of silently omitting directories.
        for path in sorted(folder.iterdir()):
            if path.is_symlink():
                raise ValueError("source symlink")
            if path.is_dir():
                visit(path)
            elif path.suffix == ".lean":
                rows.append(
                    dict(path=path.relative_to(root).as_posix(), bytes=path.stat().st_size, sha256=file_hash(path))
                )

    visit(root)
    if not rows:
        raise ValueError("no Lean files")
    return rows


def blocks(tokens, first_target, length, overlap):
    """Emit disjoint loss intervals, repeating earlier tokens for context only."""
    if not 1 <= overlap < length or not 1 <= first_target < len(tokens):
        raise ValueError("invalid coverage parameters")
    cursor = first_target
    while cursor < len(tokens):
        if first_target >= length:
            raise ValueError("role prompt too long, raise the context length")
        start = 0 if cursor == first_target else cursor - overlap
        end = min(start + length, len(tokens))
        yield tokens[start:end], cursor - start
        cursor = end


def corpus(root, rows, tokenizer, start, eos):
    for row in rows:
        path = root / row["path"]
        if path.is_symlink():
            raise ValueError("source replaced")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("source changed")
        text = raw.decode("utf-8")
        ids = tokenizer.encode(text, add_special_tokens=False, truncation=False)
        if tokenizer.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False) != text:
            raise ValueError("tokenizer cannot represent exact source " + row["path"])
        yield row["path"], [start, *ids, eos], 1


def role_example(messages, tokenizer, eos, seen):
    if type(messages) is not list or len(messages) != 3:
        raise ValueError("invalid role example")
    for m, want in zip(messages, ("system", "user", "assistant"), strict=True):
        if (
            type(m) is not dict
            or set(m) != {"role", "content"}
            or m["role"] != want
            or type(m["content"]) is not str
            or not m["content"].strip()
            or "<|" in m["content"]
        ):
            raise ValueError("invalid role content")
    prompt = tokenizer.apply_chat_template(
        messages[:2], tokenize=False, add_generation_prompt=True, enable_thinking=False
    )
    prefix = tokenizer.encode(prompt, add_special_tokens=False, truncation=False)
    key = digest(prefix)
    if key in seen or not prefix:
        raise ValueError("empty or duplicated role prompt")
    seen.add(key)
    answer = tokenizer.encode(messages[-1]["content"], add_special_tokens=False, truncation=False)
    if not answer or tokenizer.decode(answer, clean_up_tokenization_spaces=False) != messages[-1]["content"]:
        raise ValueError("lossy role target")
    return prefix + answer + [eos], len(prefix)


def teacher(path, expected, tokenizer, eos, root):
    from scripts.lean_teacher_targets import build, read

    if file_hash(path) != expected:
        raise ValueError("teacher digest mismatch")
    rows = read(path)
    if rows != build(root, rows) or file_hash(path) != expected:
        raise ValueError("teacher record differs from reviewed sources")
    seen = set()
    for obj in rows:
        tokens, first = role_example(obj["messages"], tokenizer, eos, seen)
        yield "@teacher/" + obj["task"], tokens, first


def stage(rows, domain, prior, assign):
    assignments = {r["path"]: assign(r["path"]) for r in rows}
    if not set(assignments.values()) <= set(DOMAINS):
        raise ValueError("unknown source domain")
    if len(set(prior)) != len(prior) or not set(prior) <= set(assignments.values()):
        raise ValueError("invalid domain history")
    if domain in prior:
        raise ValueError("duplicate domain")
    selected = [r for r in rows if assignments[r["path"]] == domain]
    if not selected:
        raise ValueError("empty domain")
    return selected, digest(assignments), set(prior + [domain]) == set(assignments.values())


def previous(root, base_hash, corpus_hash, role, rank, targets):
    if root is None:
        return None
    if root.is_symlink() or (root / "training.json").is_symlink():
        raise ValueError("symlinked checkpoint")
    info = json.loads((root / "training.json").read_bytes())
    if (
        info["schema"] != "codecompass.lean_causal.v1"
        or info["trained"] is not True
        or info["base_sha256"] != base_hash
        or info["corpus_sha256"] != corpus_hash
        or info["role"] != role
        or info["rank"] != rank
        or info["modules"] != targets
        or not info["domains"]
        or info["adapter_sha256"] != file_hash(root / "adapter_model.safetensors")
    ):
        raise ValueError("incompatible domain checkpoint")
    return info


def reviewed(root, role, tokenizer, eos, manifest_hash):
    """Only opt-in, digest-pinned reviewed role files. Never read unreviewed loop traces."""
    manifest = root / "manifest.json"
    if role not in ROLES or root.is_symlink() or (root / role).is_symlink() or file_hash(manifest) != manifest_hash:
        raise ValueError("invalid role manifest")
    info = json.loads(manifest.read_bytes())
    if info["schema"] != "codecompass.role_sft.v1" or not info["reviews"].get("rows"):
        raise ValueError("expected distillation manifest with reviews")
    seen = set()
    for split in ("validation", "train"):
        name = f"{role}/{split}.jsonl"
        path = root / name
        expected = info["files"][name]
        if file_hash(path) != expected["sha256"]:
            raise ValueError("role data changed")
        count = 0
        h = hashlib.sha256()
        with path.open("rb") as f:
            while line := f.readline(131073):
                if len(line) > 131072:
                    raise ValueError("oversized example")
                h.update(line)
                count += 1
                obj = json.loads(line)
                if set(obj) != {"messages"}:
                    raise ValueError("expected messages only")
                ids, first = role_example(obj["messages"], tokenizer, eos, seen)
                if split == "train":
                    yield "@" + name + ":" + str(count), ids, first
        if {"rows": count, "sha256": h.hexdigest()} != expected or (split == "train" and not count):
            raise ValueError("role count or digest mismatch")


def checkpoint(base):
    if not base.is_dir() or base.is_symlink() or not (base / "tokenizer.json").is_file():
        raise ValueError("local HF checkpoint with tokenizer.json required")
    for p in base.iterdir():
        if p.is_symlink() or p.name == "adapter_config.json":
            raise ValueError("requires standalone local base files")
    cfg = json.loads((base / "config.json").read_bytes())
    family = cfg.get("model_type")
    if family not in TYPES or cfg.get("architectures") != [TYPES[family]] or cfg.get("quantization_config") is not None:
        raise ValueError("expected dense Qwen3 or Dory2 safetensors")
    index = base / "model.safetensors.index.json"
    if index.exists():
        shards = set(json.loads(index.read_bytes())["weight_map"].values())
        if (
            (base / "model.safetensors").exists()
            or not shards
            or any(Path(n).name != n or "\\" in n or not n.endswith(".safetensors") for n in shards)
        ):
            raise ValueError("invalid shard list")
    else:
        shards = {"model.safetensors"}
    files = shards | {p.name for p in base.iterdir() if p.suffix in {".json", ".jinja", ".txt", ".model"}}
    return cfg, {n: file_hash(base / n) for n in sorted(files)}


def run(args):
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(args.output)
    if bool(args.dataset) != bool(args.review_manifest_sha256) or (args.dataset and not args.role):
        raise ValueError("dataset requires a role and review manifest hash")
    if bool(args.teacher_jsonl) != bool(args.teacher_sha256) or (
        args.teacher_jsonl and (args.dataset or args.role != "creator")
    ):
        raise ValueError("teacher mode requires creator role and pinned JSONL only")
    if args.previous and not args.domain:
        raise ValueError("previous checkpoint requires a domain")
    if min(args.epochs, args.rank) < 1 or not 0 < args.lr <= 1 or not 1 <= args.overlap < args.length:
        raise ValueError("invalid parameters")
    if args.train and not args.corpus_sha256:
        raise ValueError("pin the corpus digest from a dry run before training")
    rows = all_rows = inventory(args.source)
    fingerprint = digest(rows)
    if args.corpus_sha256 and fingerprint != args.corpus_sha256:
        raise ValueError("corpus mismatch")
    config, hashes = checkpoint(args.base)
    family = config["model_type"]
    prior = previous(args.previous, digest(hashes), fingerprint, args.role, args.rank, args.modules.split(","))
    assignment = None
    domains = []
    complete = True
    if args.domain:
        domains = prior["domains"].copy() if prior else []
        rows, assignment, complete = stage(all_rows, args.domain, domains, domain)
        if prior and prior["assignment_sha256"] != assignment:
            raise ValueError("domain partition changed")
        domains.append(args.domain)
        if not complete and (args.dataset or args.teacher_jsonl):
            raise ValueError("supervised targets allowed only at the end of the corpus")

    if args.length > config["max_position_embeddings"]:
        raise ValueError("model context exceeded")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    import transformers

    local = dict(local_files_only=True, trust_remote_code=False)
    base = str(args.base.resolve())
    tokenizer = transformers.AutoTokenizer.from_pretrained(base, **local)
    eos = tokenizer.eos_token_id
    start = tokenizer.bos_token_id if tokenizer.bos_token_id is not None else eos
    if type(eos) is not int or type(start) is not int:
        raise ValueError("tokenizer lacks EOS")

    def examples():
        yield from corpus(args.source, rows, tokenizer, start, eos)
        if args.teacher_jsonl:
            yield from teacher(args.teacher_jsonl, args.teacher_sha256, tokenizer, eos, args.source)
        if args.dataset:
            yield from reviewed(args.dataset, args.role, tokenizer, eos, args.review_manifest_sha256)

    def epoch(step=None):
        coverage = []
        total = 0.0
        for path, ids, first in examples():
            cursor = first
            batches = 0
            for batch, masked in blocks(ids, first, args.length, args.overlap):
                n = len(batch) - masked
                if n <= 0 or batch[masked:] != ids[cursor : cursor + n]:
                    raise RuntimeError("loss target mismatch")
                if step:
                    total += step(batch, masked) * n
                cursor += n
                batches += 1
            if cursor != len(ids):
                raise RuntimeError("incomplete coverage")
            coverage.append(dict(path=path, targets=cursor - first, blocks=batches, token_hash=digest(ids)))
        return coverage, total

    coverage, _ = epoch()
    count = sum(r["targets"] for r in coverage)
    if [r["path"] for r in coverage[: len(rows)]] != [r["path"] for r in rows]:
        raise RuntimeError("file coverage mismatch")
    if inventory(args.source) != all_rows:
        raise ValueError("changed source inventory")
    report = dict(
        schema="codecompass.lean_causal.v1",
        family=family,
        base_sha256=digest(hashes),
        base_files=hashes,
        corpus_sha256=fingerprint,
        files=rows,
        coverage=coverage,
        role=args.role,
        domains=domains,
        assignment_sha256=assignment,
        previous_adapter_sha256=prior["adapter_sha256"] if prior else None,
        previous_report_sha256=digest(prior) if prior else None,
        corpus_files=len(all_rows),
        stage_files=len(rows),
        selected_all_domains=complete,
        whole_corpus_trained=False,
        teacher_sha256=args.teacher_sha256,
        role_supervision=bool(args.teacher_jsonl or args.dataset),
        review_manifest_sha256=args.review_manifest_sha256,
        source_tokens=sum(r["targets"] - 1 for r in coverage[: len(rows)]),
        targets_per_epoch=count,
        length=args.length,
        overlap=args.overlap,
        versions=dict(transformers=transformers.__version__),
        seed=args.seed,
        rank=args.rank,
        lr=args.lr,
        history=[],
        trained=False,
    )
    if args.train:
        import peft
        import torch

        torch.manual_seed(args.seed)
        try:
            model_cfg = transformers.AutoConfig.from_pretrained(base, **local)
        except (ValueError, KeyError) as exc:
            raise ValueError(f"{family} unsupported by installed Transformers, remote code disabled") from exc
        device = args.device
        dtype = torch.bfloat16 if device == "cuda" and torch.cuda.is_bf16_supported() else torch.float32
        model, loading = transformers.AutoModelForCausalLM.from_pretrained(
            base, config=model_cfg, use_safetensors=True, dtype=dtype, output_loading_info=True, **local
        )
        if type(model).__name__ != TYPES[family] or any(
            loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")
        ):
            raise ValueError("incompatible model class or weights")
        model.config.use_cache = False
        targets = args.modules.split(",")
        if not set(targets) <= {
            name.split(".")[-1] for name, mod in model.named_modules() if isinstance(mod, torch.nn.Linear)
        }:
            raise ValueError("requested linear targets unavailable")
        adapter = peft.LoraConfig(task_type="CAUSAL_LM", r=args.rank, lora_alpha=args.rank * 2, target_modules=targets)
        model = peft.get_peft_model(model, adapter).to(device)
        if prior:
            from safetensors.torch import load

            raw = (args.previous / "adapter_model.safetensors").read_bytes()
            if hashlib.sha256(raw).hexdigest() != prior["adapter_sha256"]:
                raise RuntimeError("previous adapter changed")
            state = load(raw)
            template = peft.get_peft_model_state_dict(model)
            if state.keys() != template.keys() or any(v.shape != template[k].shape for k, v in state.items()):
                raise ValueError("incompatible adapter tensors")
            peft.set_peft_model_state_dict(model, state)
            if any(not torch.equal(v.cpu(), state[k]) for k, v in peft.get_peft_model_state_dict(model).items()):
                raise RuntimeError("adapter restore failed")
        model.train()
        params = [p for p in model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(params, lr=args.lr)

        def step(tokens, masked):
            optimizer.zero_grad(set_to_none=True)
            x = torch.tensor([tokens], device=device)
            labels = x.clone()
            labels[:, :masked] = -100
            loss = model(input_ids=x, labels=labels, use_cache=False).loss
            value = float(loss.item())
            if not math.isfinite(value):
                raise RuntimeError("nonfinite loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
            optimizer.step()
            return value

        for _ in range(args.epochs):
            actual, total = epoch(step)
            if actual != coverage or inventory(args.source) != all_rows:
                raise RuntimeError("training coverage changed")
            report["history"].append(dict(train_loss=total / count, targets=count))
        if checkpoint(args.base)[1] != hashes:
            raise RuntimeError("base changed")
        report["versions"].update(torch=torch.__version__, peft=peft.__version__)
        report.update(
            trained=True,
            whole_corpus_trained=complete,
            trainable_parameters=sum(p.numel() for p in params),
            device=device,
            dtype=str(dtype),
            modules=targets,
            loops=getattr(model_cfg, "n_recurrent_loops", None),
        )
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        out = Path(temp) / "result"
        out.mkdir(mode=0o700)
        if args.train:
            model.save_pretrained(out, safe_serialization=True, save_embedding_layers=False)
            report["adapter_sha256"] = file_hash(out / "adapter_model.safetensors")
        (out / "training.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        out.rename(args.output)
    return {k: v for k, v in report.items() if k not in {"coverage", "files", "base_files"}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "base", "output", "dataset"):
        parser.add_argument("--" + name, type=Path, required=name != "dataset")
    parser.add_argument("--role", choices=ROLES)
    parser.add_argument("--domain", choices=DOMAINS)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--teacher-jsonl", type=Path)
    parser.add_argument("--teacher-sha256")
    parser.add_argument("--review-manifest-sha256")
    parser.add_argument("--corpus-sha256")
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--length", type=int, default=512)
    parser.add_argument("--overlap", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--rank", type=int, default=8)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--lr", type=float, default=0.0001)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--modules", default="q_proj,v_proj")
    print(json.dumps(run(parser.parse_args())))


if __name__ == "__main__":
    main()
