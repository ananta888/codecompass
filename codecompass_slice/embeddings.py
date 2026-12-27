"""Local multilingual MiniLM. No network, model download or code execution on query."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

from .retrieval import CAMEL

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
DIGESTS = {
    "model.onnx": "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
    "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
}


def describe(row):
    name = row.get("attributes", {}).get("qualified_name") or row["symbol"]
    return " ".join(CAMEL.sub(" ", name[:512]).replace("_", " ").replace(".", " ").lower().split())


def verified(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == DIGESTS[path.name]


class MiniLM:
    """CPU inference with attention-masked mean pooling and unit vectors."""

    def __init__(self, directory):
        root = Path(directory)
        if not all(verified(root / name) for name in DIGESTS):
            raise ValueError("unexpected MiniLM file digest")
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as exc:
            raise RuntimeError("install CodeCompass with [embeddings]") from exc
        self.np = np
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def encode(self, texts):
        np = self.np
        tokens = self.tokenizer.encode_batch(texts)
        arrays = {
            "input_ids": np.array([t.ids for t in tokens], dtype=np.int64),
            "attention_mask": np.array([t.attention_mask for t in tokens], dtype=np.int64),
        }
        if "token_type_ids" in self.inputs:
            arrays["token_type_ids"] = np.zeros_like(arrays["input_ids"])
        hidden = self.session.run(None, arrays)[0]
        mask = arrays["attention_mask"][:, :, None].astype(np.float32)
        pooled = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
        return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)

    def index(self, rows, cache=None):
        self.keys = sorted(rows)
        texts = [describe(rows[k]) for k in self.keys]
        if cache is None:
            cache = (
                Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "codecompass" / "minilm-v2.sqlite"
            )
        cache = Path(cache)
        db = None
        try:
            cache.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            db = sqlite3.connect(cache, timeout=2)
            db.execute("CREATE TABLE IF NOT EXISTS embeddings (key TEXT PRIMARY KEY, vec BLOB, digest TEXT)")
            self._vectors(texts, db)
        except (OSError, sqlite3.Error):
            self._vectors(texts, None)
        finally:
            if db is not None:
                db.close()

    def _vectors(self, texts, db):
        np = self.np
        unique = dict.fromkeys(texts)
        keys = {t: hashlib.sha256((REVISION + "\0" + t).encode()).hexdigest() for t in unique}
        if db is not None:
            for t, k in keys.items():
                row = db.execute("SELECT vec,digest FROM embeddings WHERE key=?", (k,)).fetchone()
                if not row or not isinstance(row[0], bytes) or len(row[0]) != 384 * 4:
                    continue
                if hashlib.sha256(row[0]).hexdigest() != row[1]:
                    continue
                vec = np.frombuffer(row[0], dtype="<f4")
                if np.isfinite(vec).all() and abs(np.linalg.norm(vec) - 1) < 1e-4:
                    unique[t] = vec
        todo = [t for t, v in unique.items() if v is None]
        self.reused = len(unique) - len(todo)
        self.encoded = len(todo)
        for start in range(0, len(todo), 32):
            batch = todo[start : start + 32]
            # Dynamic int8 activation ranges depend on the other inputs.
            # Batch disk writes only. A single symbol must encode identically
            # during a cold build and during a one-symbol incremental update.
            vectors = [self.encode([t])[0] for t in batch]
            for t, vec in zip(batch, vectors, strict=True):
                unique[t] = vec
            if db is not None:
                with db:
                    for t in batch:
                        raw = unique[t].astype("<f4").tobytes()
                        db.execute(
                            "INSERT OR REPLACE INTO embeddings VALUES (?,?,?)",
                            (keys[t], raw, hashlib.sha256(raw).hexdigest()),
                        )
        self.matrix = np.array([unique[t] for t in texts], dtype=np.float32)

    def scores(self, question):
        if not self.keys:
            return {}
        similarity = self.np.einsum("ij,j->i", self.matrix, self.encode([question])[0])
        return {
            self.keys[i]: float(similarity[i])
            for i in similarity.argsort(kind="stable")[::-1][:100]
            if similarity[i] >= 0.32
        }
