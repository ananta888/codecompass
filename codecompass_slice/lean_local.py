"""Optional explicit loopback-only llama.cpp inference. No tools or code execution."""

import http.client
import json
import re

from .lean_recursive import audit, recursive_prompt


def port_from_url(url):
    m = re.fullmatch(r"http://(?:localhost|127[.]0[.]0[.]1):([0-9]{1,5})/?", url)
    if not m or not 1 <= int(m[1]) <= 65535:
        raise ValueError("Expected http://127.0.0.1:PORT")
    return int(m[1])


def chatml(messages):
    prompt = ""
    for m in messages:
        text = m["content"]
        if "<|" in text:
            raise ValueError("Reserved ChatML control prefix in evidence")
        prompt += f"<|im_start|>{m['role']}\n{text}<|im_end|>\n"
    return prompt + "<|im_start|>assistant\n<think>\n\n</think>\n\n"


def _request(port, messages, choices=None, *, limit=235):
    data = dict(
        prompt=chatml(messages),
        temperature=0,
        seed=42,
        cache_prompt=False,
        stop=["<|im_end|>", "<|endoftext|>"],
        n_predict=limit,
    )
    if choices:
        data.update(grammar="root ::= [" + "".join(choices) + "]", n_predict=1)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
    try:
        conn.request("POST", "/completion", json.dumps(data), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local model HTTP {response.status}")
        payload = json.loads(response.read(2_000_000))
    finally:
        conn.close()
    if payload.get("truncated", True):
        raise RuntimeError("Missing or truncated model input")
    return {k: payload[k] for k in ("content", "tokens_evaluated", "tokens_predicted", "stop_type")}


def run_local(reply, server, *, depth=2, budget=5, staged=False, ncm="native", plan=None):
    port = port_from_url(server)
    costs = []

    def select(messages, options):
        result = _request(port, messages, options)
        costs.append(result["tokens_evaluated"])
        return result["content"]

    bundle = recursive_prompt(reply, choose=select, depth=depth, budget=budget, ncm=ncm, plan=plan)
    if not bundle["messages"]:
        raise RuntimeError("No verified prompt: " + str(bundle["verification"]))
    if staged:
        from .lean_multistage import multistage

        result = multistage(port, bundle, reply["question"])
    else:
        result = _request(port, bundle["messages"])
    return dict(
        schema="codecompass.lean_mini.v1",
        mode="multistage" if staged else "recursive",
        manifest_hash=reply["manifest_hash"],
        ncm=bundle["ncm"],
        warnings=bundle["warnings"],
        answer_verified=False,
        **result,
        context=bundle["context"],
        trace=bundle["trace"],
        visited=bundle["visited"],
        verification=bundle["verification"],
        citations=bundle["citations"],
        selector_input_tokens=costs,
        audit=audit(result["content"], bundle),
    )
