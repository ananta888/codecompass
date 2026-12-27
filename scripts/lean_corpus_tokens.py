"""Write a private, per-file Lean token stream using two pinned CPU libllama ABIs.

Requires NumPy. Run once per model in a fresh process with trusted libraries.
The NPZ contains reversible source text. Never commit it or use it as a summary.
"""

import argparse
import ctypes as ct
import hashlib
import json
import os
import platform
from pathlib import Path

# Only these tested x86-64 Linux libraries share the layout used below.
LIBS = {
    "1eaf7ec2b4ed747cf5034a3fc7f9b4614a92c88b72bddfd7e3268885de118b83": "b13727",
    "1a27dc4b4743fe2fb9a42fecd3d56c33a45a7356ca3cadd4632b6d42c8773886": "c7a2009584dce855eb7dece379010e89f1ceb521",
}


class Params(ct.Structure):
    """Opaque defaults except for the frozen GPU layer and vocabulary-only fields."""

    _fields_ = [
        ("pre", ct.c_uint64 * 2),
        ("n_gpu_layers", ct.c_int32),
        ("opaque", ct.c_ubyte * 52),
        ("vocab_only", ct.c_bool),
        ("tail", ct.c_ubyte * 7),
    ]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Vocab:
    def __init__(self, library, model):
        self.library_sha256 = sha(library)
        if self.library_sha256 not in LIBS or platform.machine() != "x86_64" or platform.system() != "Linux":
            raise ValueError("Unrecognized library or platform. Verify the llama_model_params ABI first.")
        if ct.sizeof(Params) != 80 or Params.vocab_only.offset != 72 or Params.n_gpu_layers.offset != 16:
            raise RuntimeError("ABI mismatch")
        api = ct.CDLL(str(library.resolve()))
        self.api = api
        ptr, num, flag = ct.c_void_p, ct.c_int32, ct.c_bool

        def bind(name, result, *args):
            f = getattr(api, "llama_" + name)
            f.argtypes = args
            f.restype = result
            return f

        params = bind("model_default_params", Params)()
        params.n_gpu_layers = 0
        params.vocab_only = True
        load = bind("model_load_from_file", ptr, ct.c_char_p, Params)
        get = bind("model_get_vocab", ptr, ptr)
        self.free = bind("model_free", None, ptr)
        size = bind("vocab_n_tokens", num, ptr)
        self.encode = bind("tokenize", num, ptr, ct.c_char_p, num, ptr, num, flag, flag)
        self.decode = bind("detokenize", num, ptr, ptr, num, ptr, num, flag, flag)
        self.model = load(os.fsencode(model), params)
        if not self.model:
            raise RuntimeError("Could not load GGUF vocabulary")
        self.vocab = get(self.model)
        if not self.vocab:
            self.close()
            raise RuntimeError("Missing vocabulary")
        self.size = size(self.vocab)

    def close(self):
        if self.model:
            self.free(self.model)
            self.model = None

    def tokenize(self, data):
        import numpy as np

        if not self.model:
            raise ValueError("Closed vocabulary")
        # No BOS, template, terminal token, special-token parsing or whitespace normalization.
        tokens = np.empty(len(data) + 16, dtype=np.int32)
        n = self.encode(self.vocab, data, len(data), tokens.ctypes.data, len(tokens), False, False)
        if n < 0 or n > len(tokens):
            raise ValueError("Token expansion beyond budget")
        reconstructed = ct.create_string_buffer(len(data) + 16)
        m = self.decode(self.vocab, tokens.ctypes.data, n, reconstructed, len(reconstructed), False, False)
        if m != len(data) or reconstructed.raw[:m] != data:
            raise ValueError("Detokenization changed source bytes")
        return tokens[:n].copy()


def corpus(repo, vocab, expected=794):
    """Manifest hash is SHA-256 of compact UTF-8 JSON [[relative_path, file_sha256], ...]."""
    import numpy as np

    repo = repo.resolve(strict=True)
    names = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*.lean"))
    if not names or len(names) != expected:
        raise ValueError(f"Expected {expected} Lean files, got {len(names)}")
    hashes = []
    tokens = []
    offsets = [0]
    total_bytes = 0
    for name in names:
        path = repo / name
        if not path.is_file() or path.resolve() != path or path.stat().st_size > 16_000_000:
            raise ValueError("Expected bounded regular files without symlinks")
        data = path.read_bytes()
        data.decode("utf-8")
        total_bytes += len(data)
        hashes.append(hashlib.sha256(data).hexdigest())
        t = vocab.tokenize(data)
        if (
            t.ndim != 1
            or t.dtype != np.int32
            or bool(len(t)) != bool(data)
            or (len(t) and (t.min() < 0 or t.max() >= vocab.size))
        ):
            raise ValueError("Invalid token stream")
        tokens.append(t)
        offsets.append(offsets[-1] + len(t))
    flat = np.concatenate(tokens)
    bounds = np.array(offsets, dtype=np.int64)
    manifest = json.dumps(list(zip(names, hashes, strict=True)), ensure_ascii=False, separators=(",", ":")).encode()
    return dict(
        tokens=flat,
        offsets=bounds,
        paths=np.array(names),
        file_sha256=np.array(hashes),
        sha256=hashlib.sha256(manifest).hexdigest(),
        token_sha256=hashlib.sha256(flat.tobytes()).hexdigest(),
        offsets_sha256=hashlib.sha256(bounds.tobytes()).hexdigest(),
        vocab_size=vocab.size,
        source_bytes=total_bytes,
        roundtrips=len(names),
        add_special=False,
        parse_special=False,
    )


def save(output, items):
    import numpy as np

    with open(output, "xb", opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
        np.savez(stream, **items)
    with np.load(output, allow_pickle=False) as archive:
        if set(archive.files) != set(items) or any(not np.array_equal(archive[k], v) for k, v in items.items()):
            raise RuntimeError("NPZ verification failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "library", "model", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected", type=int, default=794)
    args = parser.parse_args()
    vocab = Vocab(args.library, args.model)
    try:
        items = corpus(args.repo, vocab, args.expected)
    finally:
        vocab.close()
    items.update(library_sha256=vocab.library_sha256, runner=LIBS[vocab.library_sha256], model_sha256=sha(args.model))
    save(args.output, items)
    print(json.dumps({k: v for k, v in items.items() if isinstance(v, (str, int))} | {"tokens": len(items["tokens"])}))


if __name__ == "__main__":
    main()
