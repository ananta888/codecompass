"""Private causal states for short German answers from one frozen local GGUF."""

import hashlib
import http.client
import json
import sys
from pathlib import Path


def request(port, path, **data):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=240)
    try:
        conn.request("POST", path, json.dumps(data), {"Content-Type": "application/json"})
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError((res.status, path))
        return json.loads(res.read(16_000_000))
    finally:
        conn.close()


def extract(file, port, model, dest):
    import numpy as np

    states = []
    labels = []
    groups = []
    ids = []
    seen = {}
    for raw in file.read_text().splitlines():
        r = json.loads(raw)
        tag = r["split"]
        key = r["i"]
        if seen.setdefault(key, tag) != tag:
            raise ValueError("split leakage")

        def encode(text):
            return request(port, "/tokenize", content=text, add_special=False)["tokens"]

        prompt = encode("Frage: " + r["question"] + "\nAntwort:")
        answer = encode(" " + r["answer"])
        tokens = prompt + answer
        if not prompt or not answer or len(tokens) > 220:
            raise ValueError("unexpected length")

        def hidden(t):
            result = request(port, "/embedding", content=t, embd_normalize=-1)
            return np.array(result[0]["embedding"], dtype=np.float32)

        h = hidden(tokens)
        if h.ndim != 2 or len(h) != len(tokens) or not np.isfinite(h).all():
            raise ValueError("invalid hidden states")
        if not states:
            # Keep batch geometry fixed and alter every future token.
            replacement = [1 if token != 1 else 2 for token in answer]
            v = hidden(prompt + replacement)[: len(prompt)]
            err = np.linalg.norm(v - h[: len(prompt)]) / np.linalg.norm(v)
            print("prefix relative error", err, flush=True)
            if not err < 1e-4:
                raise ValueError("causal check failed")
        states.extend(h[len(prompt) - 1 : -1])
        labels.extend(answer)
        groups.extend([tag] * len(answer))
        ids.extend([key] * len(answer))
        print(tag, key, len(tokens), len(answer), flush=True)
    with model.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    with dest.open("xb") as f:
        np.savez(
            f,
            x=states,
            y=labels,
            groups=groups,
            ids=ids,
            model=sha,
            source=hashlib.sha256(file.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    extract(Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
