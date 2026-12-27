import json
import tempfile
import unittest
from pathlib import Path

from scripts.lean_causal_lora import (
    blocks,
    checkpoint,
    corpus,
    domain,
    file_hash,
    inventory,
    previous,
    reviewed,
    stage,
    teacher,
)


class ByteTokenizer:
    def encode(self, text, **kwargs):
        return list(text.encode())

    def decode(self, ids, **kwargs):
        return bytes(ids).decode()

    def apply_chat_template(self, messages, **kwargs):
        return messages[0]["content"] + "\n" + messages[1]["content"]


class CausalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.file = self.root / "Main.lean"
        self.file.write_bytes("theorem α : 2 = 2 := rfl\r\n".encode())

    def test_exact_coverage(self):
        for size in range(2, 27):
            for length in range(2, 11):
                for overlap in range(1, length):
                    for first in {1, min(length, size) - 1}:
                        tokens = list(range(size))
                        chunks = list(blocks(tokens, first, length, overlap))
                        self.assertEqual(chunks[0][0][:first], tokens[:first])
                        self.assertTrue(all(0 < m < len(c) <= length for c, m in chunks))
                        self.assertEqual([x for c, m in chunks for x in c[m:]], tokens[first:])
        for params in [(1, 4, 0), (1, 4, 4), (4, 4, 1)]:
            with self.assertRaises(ValueError):
                list(blocks(list(range(10)), *params))

    def test_source_pinning(self):
        (self.root / "Empty.lean").touch()
        rows = inventory(self.root)
        items = list(corpus(self.root, rows, ByteTokenizer(), 901, 902))
        self.assertEqual(items[0], ("Empty.lean", [901, 902], 1))
        self.assertEqual(items[1], ("Main.lean", [901, *self.file.read_bytes(), 902], 1))
        self.file.write_text("changed")
        with self.assertRaises(ValueError):
            list(corpus(self.root, rows, ByteTokenizer(), 901, 902))
        (self.root / "Alias.lean").symlink_to(self.file)
        with self.assertRaises(ValueError):
            inventory(self.root)

    def test_no_lossy_decoding(self):
        tokenizer = ByteTokenizer()
        tokenizer.decode = lambda *a, **kw: ""
        with self.assertRaises(ValueError):
            list(corpus(self.root, inventory(self.root), tokenizer, 901, 902))

    def test_domain_selection(self):
        rows = [{"path": "Lib/Analytic/A.lean"}, {"path": "Main.lean"}]
        selected, signature, end = stage(rows, "analytic", [], domain)
        self.assertEqual(selected, rows[:1])
        self.assertFalse(end)
        self.assertEqual(stage(rows, "final", ["analytic"], domain), (rows[1:], signature, True))
        for prior in [["analytic"], ["final", "final"], ["other"]]:
            with self.assertRaises(ValueError):
                stage(rows, "analytic", prior, domain)
        with self.assertRaises(ValueError):
            stage(rows, "geometry", [], domain)

    def test_adapter_binding(self):
        adapter = self.root / "adapter_model.safetensors"
        adapter.write_bytes(b"fixture only")
        report = dict(
            schema="codecompass.lean_causal.v1",
            trained=True,
            base_sha256="b",
            corpus_sha256="c",
            role="creator",
            rank=2,
            modules=["q_proj"],
            domains=["analytic"],
            adapter_sha256=file_hash(adapter),
        )
        (self.root / "training.json").write_text(json.dumps(report))

        def load(role):
            return previous(self.root, "b", "c", role, 2, ["q_proj"])

        self.assertEqual(load("creator"), report)
        with self.assertRaises(ValueError):
            load("critic")
        adapter.write_bytes(b"different")
        with self.assertRaises(ValueError):
            load("creator")

    def test_shard_paths(self):
        (self.root / "config.json").write_text(json.dumps(dict(model_type="dory2", architectures=["Dory2ForCausalLM"])))
        (self.root / "tokenizer.json").write_text("{}")
        (self.root / "part.safetensors").write_bytes(b"fixture only")
        idx = self.root / "model.safetensors.index.json"
        idx.write_text(json.dumps({"weight_map": {"x": "part.safetensors"}}))
        self.assertIn("part.safetensors", checkpoint(self.root)[1])
        idx.write_text(json.dumps({"weight_map": {"x": "../part.safetensors"}}))
        with self.assertRaises(ValueError):
            checkpoint(self.root)

    def test_only_reviewed_role_targets(self):
        (self.root / "creator").mkdir()
        files = {}
        for split in ("validation", "train"):
            name = f"creator/{split}.jsonl"
            path = self.root / name
            messages = [
                dict(role=role, content=text)
                for role, text in zip(("system", "user", "assistant"), ("s", split, "a"), strict=True)
            ]
            path.write_text(json.dumps(dict(messages=messages)) + "\n")
            files[name] = dict(rows=1, sha256=file_hash(path))
        mf = self.root / "manifest.json"
        mf.write_text(json.dumps(dict(schema="codecompass.role_sft.v1", reviews=dict(rows=2), files=files)))

        def training():
            return list(reviewed(self.root, "creator", ByteTokenizer(), 902, file_hash(mf)))

        data = training()
        self.assertEqual(len(data), 1)
        _, ids, first = data[0]
        self.assertEqual(ids[first:], [ord("a"), 902])
        path.write_text("{}\n")
        with self.assertRaises(ValueError):
            training()
        with self.assertRaises(ValueError):
            list(teacher(path, "untrusted", ByteTokenizer(), 902, self.root))
