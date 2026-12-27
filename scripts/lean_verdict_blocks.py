"""Continue the pinned Qwen3 verifier projection on disjoint Lean source blocks, CPU only."""

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codecompass_slice.lean_recursive import _chat
from codecompass_slice.lean_roles import _messages
from scripts import lean_verdict_lora as lv
from scripts.lean_blind_controls import SYSTEM, VOTE
from scripts.lean_verdict_training import paired

PIN = "7a394cb2985869e70e00764bc7a9550611c3623cdb97e5e7dcbd7a0782749f16"
CONFIG = "88d03d588ac990dec808303cea8ef0dac4b2c2b5cc904ea427ed05c0f2f0b899"
SIZES = {"train1": 48, "train2": 48, "validation": 12, "test": 36}
PLAN = dict(
    arch=lv.MODEL,
    revision=lv.REVISION,
    previous=PIN,
    seed=42,
    role="verifier",
    weight_dtype="bfloat16",
    projection="model.layers.27.self_attn.o_proj",
    rank=8,
    alpha=16,
    loss="three-digit cross entropy",
    train_order=["train1", "train2"],
    batch=48,
    steps_per_block=200,
    optimizer="AdamW reset per block",
    learning_rate=0.003,
    weight_decay=0.0,
    gradient_clip=1.0,
    feature_batch=2,
    cpu_threads=2,
    checkpoint="lowest validation loss steps 1..200 per block. Start block two from best of block one",
    selection="lowest validation loss of previous, block one, block two, earliest tie",
    gate="versus both base and previous, fewer false negatives, no tradeoff and no increase in total errors",
    scope="lexical_source_only",
    deployment=False,
)


def guard(files):
    """Check all contrast triples and withhold the entire file group."""
    if set(files) != set(SIZES):
        raise ValueError("Missing or unexpected block")
    owners = {}
    ids = set()
    groups = {}
    for name, rows in files.items():
        n = SIZES[name]
        if len(rows) != n or Counter(row["label"] for row in rows) != dict.fromkeys(range(3), n // 3):
            raise ValueError("Expected balanced contrasts")
        domains = {row["domain"] for row in rows}
        if len(domains) != 1:
            raise ValueError("Expected one domain per block")
        for r in rows:
            source, proposal, label = r["source"], r["proposal"], r["label"]
            if type(label) is not int or (source is not None and (not isinstance(source, str) or not source.strip())):
                raise ValueError("Invalid source or label")
            if (
                not isinstance(proposal, str)
                or not proposal.strip()
                or label != (2 if source is None else int(source == proposal))
            ):
                raise ValueError("Incorrect comparison label")
            if r["id"] in ids:
                raise ValueError("Duplicate case")
            ids.add(r["id"])
            if label == 0:
                index = source.index(r["name"]) + len(r["name"]) - 1
                if (
                    not r["name"]
                    or source[:index] != proposal[:index]
                    or source[index + 1 :] != proposal[index + 1 :]
                    or len(source) != len(proposal)
                ):
                    raise ValueError("Expected one changed final character of the name")
            key = (name, r["file"], r["file_sha256"], r["name"], r["line"])
            group = groups.setdefault(key, {})
            if label in group:
                raise ValueError("Repeated probe class")
            group[label] = r
            for field, value in (
                ("domain", r["domain"]),
                ("file", r["file"]),
                ("hash", r["file_sha256"]),
                ("name", r["name"].casefold()),
                ("text", source),
                ("text", proposal),
            ):
                if value is None:
                    continue
                normalized = " ".join(value.split())
                if not normalized or owners.setdefault((field, normalized), name) != name:
                    raise ValueError("Leaked domain, file or text")
    for group in groups.values():
        if (
            set(group) != set(range(3))
            or group[0]["source"] != group[1]["source"]
            or group[2]["proposal"] != group[1]["proposal"]
        ):
            raise ValueError("Incomplete contrast triple")


def controls(rows):
    out = []
    for r in rows:
        item = json.dumps(dict(Quelltext=r["source"], Vorschlag=r["proposal"]), ensure_ascii=False)
        messages = _messages("verifier", _chat(SYSTEM, item + "\n" + VOTE))
        out.append((r["id"], "verifier", str(r["label"]), messages))
    return out


def inputs(data):
    files = {}
    hashes = {}
    for key in SIZES:
        path = data / f"{key}.jsonl"
        hashes[key] = lv.sha(path)
        files[key] = list(map(json.loads, path.read_text(encoding="utf-8").splitlines()))
        if lv.sha(path) != hashes[key]:
            raise ValueError("Input changed")
    guard(files)
    return files, hashes


def choose(losses):
    import math

    if not losses or not all(math.isfinite(v) for v in losses.values()):
        raise ValueError("Invalid validation values")
    return min(losses, key=losses.get)


def approved(checks):
    checks = list(checks)
    return len(checks) == 2 and all(
        r["fewer_false_negatives_without_tradeoff"] and r["introduced"] <= r["fixed"] for r in checks
    )


def run(base, previous, data, output):
    import resource

    started = time.monotonic()
    if lv.sha(previous / "adapter_model.safetensors") != PIN or lv.sha(previous / "adapter_config.json") != CONFIG:
        raise ValueError("Wrong previous verifier")
    lv.verify_model(base)
    files, hashes = inputs(data)
    output.mkdir(mode=0o700)

    def write(name, obj):
        (output / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")

    plan = dict(PLAN, sha256=hashes, domains={k: v[0]["domain"] for k, v in files.items()}, sizes=SIZES)
    write("plan.json", plan)
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TOKENIZERS_PARALLELISM="false",
        ONEDNN_PRIMITIVE_CACHE_CAPACITY="16",
        OMP_NUM_THREADS="2",
        MKL_NUM_THREADS="2",
        OPENBLAS_NUM_THREADS="1",
    )
    import shutil

    import peft
    import torch
    import transformers
    from peft import PeftModel, get_peft_model_state_dict, set_peft_model_state_dict
    from safetensors.torch import load_file, save_file
    from transformers import AutoTokenizer, Qwen3ForCausalLM

    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.manual_seed(PLAN["seed"])
    tok = AutoTokenizer.from_pretrained(base, local_files_only=True, trust_remote_code=False)
    if [tok.encode(str(i), add_special_tokens=False) for i in range(3)] != [[15], [16], [17]]:
        raise ValueError("Wrong tokenizer")
    core = Qwen3ForCausalLM.from_pretrained(
        base, local_files_only=True, use_safetensors=True, dtype=torch.bfloat16, attn_implementation="sdpa"
    )
    core.config.use_cache = False
    core.requires_grad_(False)
    model = PeftModel.from_pretrained(core, previous, is_trainable=True, local_files_only=True)
    model.eval()
    head = core.lm_head.weight[[15, 16, 17]].detach().float()
    params = [p for p in model.parameters() if p.requires_grad]
    if len(params) != 2 or sum(p.numel() for p in params) != 24576:
        raise ValueError("Unexpected projection")

    def load(path):
        state = load_file(path / "adapter_model.safetensors")
        set_peft_model_state_dict(model, state)
        actual = get_peft_model_state_dict(model)
        if state.keys() != actual.keys() or any(not torch.equal(v, actual[k]) for k, v in state.items()):
            raise RuntimeError("Adapter state mismatch")

    load(previous)

    def prepare(key):
        rows = controls(files[key])
        ids = lv.encode(tok, rows)
        cached = []
        with torch.no_grad(), model.disable_adapter():
            for i in range(0, len(ids), PLAN["feature_batch"]):
                partial = lv.freeze(torch, core, ids[i : i + PLAN["feature_batch"]], tok.pad_token_id)
                cached.append(partial)
            values = tuple(torch.cat(xs) for xs in zip(*cached, strict=True))
            lv.logits(torch, core, values, head, check=True)
        print("frozen", key, "tokens", sum(map(len, ids)), flush=True)
        return values, torch.tensor([int(row[2]) for row in rows]), rows, ids

    val, labels, _, _ = prepare("validation")

    def ce(cache, y):
        return torch.nn.functional.cross_entropy(lv.logits(torch, core, cache, head), y)

    with torch.no_grad():
        losses = {"previous": ce(val, labels).item()}
    checkpoints = {"previous": previous}
    curves = {}
    for key in PLAN["train_order"]:
        x, y, _, _ = prepare(key)
        opt = torch.optim.AdamW(params, lr=PLAN["learning_rate"], weight_decay=PLAN["weight_decay"])
        trace = []
        best = None
        for step in range(1, PLAN["steps_per_block"] + 1):
            model.train()
            opt.zero_grad(set_to_none=True)
            loss = ce(x, y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, PLAN["gradient_clip"], error_if_nonfinite=True)
            opt.step()
            model.eval()
            with torch.no_grad():
                value = ce(val, labels).item()
            trace.append(dict(step=step, training=loss.item(), validation=value))
            if best is None or value < best["validation"]:
                best = trace[-1]
                state = {k: v.detach().clone() for k, v in get_peft_model_state_dict(model).items()}
        losses[key] = best["validation"]
        target = output / key
        target.mkdir(mode=0o700)
        shutil.copyfile(previous / "adapter_config.json", target / "adapter_config.json")
        save_file(state, target / "adapter_model.safetensors", metadata={"format": "pt"})
        load(target)
        checkpoints[key] = target
        curves[key] = dict(
            best=best, first=trace[0], last=trace[-1], sha256=lv.sha(target / "adapter_model.safetensors")
        )
        write(key + ".json", trace)
        print("complete", key, curves[key], flush=True)
    selected = choose(losses)
    write("selection.json", dict(selected=selected, validation_loss=losses))
    held, _, test_rows, test_ids = prepare("test")
    reports = {}

    def classify():
        votes = lv.logits(torch, core, held, head).argmax(-1).tolist()
        return lv.evaluate(test_rows, test_ids, votes, hashes["test"])

    with torch.no_grad():
        with model.disable_adapter():
            reports["base"] = classify()
        for name, path in checkpoints.items():
            load(path)
            reports[name] = classify()
    metrics = {name: paired(reports["base"], report)["verifier"] for name, report in reports.items()}
    checks = {k: paired(reports[k], reports[selected])["verifier"] for k in ("base", "previous")}
    write("predictions.json", reports)
    report = dict(
        schema="codecompass.lean_verdict_blocks.v1",
        plan=plan,
        versions=dict(torch=torch.__version__, peft=peft.__version__, transformers=transformers.__version__),
        selected=selected,
        validation_loss=losses,
        steps=curves,
        gate_passed=approved(checks.values()),
        comparisons=checks,
        by_checkpoint={k: v["after"] for k, v in metrics.items()},
        elapsed_s=time.monotonic() - started,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    write("report.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "base", "previous", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))))
