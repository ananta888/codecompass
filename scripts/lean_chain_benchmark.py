"""Replay the 12 Lean questions against a local llama.cpp server or just export prompts.

Use grh-compact/src from the revision pinned in riemann_rag.py. Start llama-server
separately with Qwen3-1.7B Q4_K_M, four slots and 2048 tokens per slot. The runner
checks input fingerprints before sending any prompts. Scores require separate review.
"""

import argparse
import hashlib
import http.client
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codecompass_slice.lean_context import SYSTEM  # noqa: E402
from codecompass_slice.manifest import scan_repository  # noqa: E402
from codecompass_slice.query_service import SliceQueryService  # noqa: E402
from scripts.riemann_rag import CASES, EXTRA, MANIFEST, REV  # noqa: E402

ORDER = (5, 12, 8, 6, 9, 10, 4, 1, 7, 11, 2, 3)
SYSTEM_HASH = "8159157d88db41e0dc0de5c679cb525e252007776bf3d15e8b605e093a36c709"
# UTF-8 SHA-256 over newline-separated ordered declaration IDs, indexed by question.
ID_HASHES = (
    "575cc21540de8e79f8348dec6cfc010684ced2cc40c1fb4b8ec72b044a2abcfe",
    "6742fd29e439ef5e268c97871d6a208f2e3ce9e6705467b6a7970a72805f9275",
    "198d9628b086851e379f614529a0aba6dba6349107219925f48029ebb763d8e3",
    "59227f93b8d35116c16e6e405b4aa1d066fb2637a91b55e253fc34600cf5cd3e",
    "c29f15be6bdc9dec8398f25c7afb2902684278f3b38409ba1338a394eb27e091",
    "968273643851e9e23c47c29cd14c1915572020765f32e5a257856eb5a80ee0c2",
    "cac97350a74a7af070ba028758d04cba02ca8d50613afb2f58b5d09947f4ccc4",
    "4ce1c416f62f97565a4f0bcc348b6f9db3256c4c513056bec7d29825930a3373",
    "8d6111aa8bac976faffbcaaa2cd23060363d8742efe54229d6e62a7e2333c3c7",
    "6fabaf710c6538213170ada86d9eb46aa716aae69714b3a3333ea5bce84378b0",
    "da2bb2495e61c2d612d80b9b95f5588ad82492ba68dd84a6443d5c5758e22880",
    "c49203aef75cf0296d06ac31a652d6ea976fd721f430e644183bb5f5019b3cc6",
)
SETTINGS = dict(n_predict=235, temperature=0, seed=42, cache_prompt=False, stop=["<|im_end|>", "<|endoftext|>"])


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def prepare(service):
    if digest(SYSTEM) != SYSTEM_HASH or service.manifest_hash != MANIFEST:
        raise ValueError("System prompt or index differs from the baseline")
    for number in ORDER:
        question = (CASES + EXTRA)[number - 1][0]
        reply = service.query(question, limit=5)
        ids = [card["id"] for card in (reply.get("lean_context") or {}).get("cards", [])]
        if digest("\n".join(ids)) != ID_HASHES[number - 1]:
            raise ValueError(f"Question {number}: declaration IDs or order changed")
        text = (reply.get("lean_chain") or {}).get("text")
        if not text or reply["manifest_hash"] != MANIFEST or reply.get("stale_sources"):
            raise ValueError(f"Question {number}: missing chain or stale input")
        prompt = (
            f"<|im_start|>system\n{SYSTEM}<|im_end|>\n<|im_start|>user\n"
            f"Quellen:\n{text}\n\nFrage: {question}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        yield dict(
            i=number,
            key=digest(f"{number}lean20261227")[:6],
            q=question,
            ids=ids,
            context=text,
            prompt=prompt,
            revision=REV,
            manifest=MANIFEST,
            settings=SETTINGS,
        )


def complete(port, row):
    # Direct loopback connection only. Never follow redirects or use ambient proxy settings.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=360)
    try:
        payload = json.dumps(dict(prompt=row["prompt"], **SETTINGS))
        conn.request("POST", "/completion", payload, {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Question {row['i']}: server returned HTTP {response.status}")
        data = json.load(response)
    finally:
        conn.close()
    if data["truncated"]:
        raise ValueError(f"Question {row['i']}: input truncated, check server context size")
    fields = ("content", "stop_type", "tokens_predicted", "tokens_evaluated", "truncated", "timings")
    return dict(row, **{k: data[k] for k in fields}, model=data.get("model"))


def loopback_port(server):
    match = re.fullmatch(r"http://(?:127[.]0[.]0[.]1|localhost):([0-9]{1,5})/?", server)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise argparse.ArgumentTypeError("Use http://127.0.0.1:PORT")
    return int(match[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New JSONL file")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--server", type=loopback_port, metavar="http://127.0.0.1:PORT")
    mode.add_argument("--dry-run", action="store_true", help="Export prompts without model calls")
    args = parser.parse_args()
    if scan_repository(args.repo).manifest_hash != MANIFEST:
        parser.error(f"Expected grh-compact/src from lsernau/grh-lean at {REV}")
    rows = list(prepare(SliceQueryService(repo_root=args.repo, index_path=args.index)))
    with args.output.open("x", encoding="utf-8") as output, ThreadPoolExecutor(max_workers=4) as pool:
        results = rows if args.dry_run else pool.map(lambda row: complete(args.server, row), rows)
        for result in results:
            print(json.dumps(result, ensure_ascii=False), file=output, flush=True)


if __name__ == "__main__":
    main()
