"""Offline role training input tests. No optional dependencies required."""

import hashlib
import json
import unittest
from argparse import Namespace
from pathlib import Path
from tempfile import TemporaryDirectory

from codecompass_slice.lean_local import chatml
from scripts.lean_train_lora import dataset, encode_example, train


class Tokenizer:
    unk_token_id = 0

    def encode(self, text, *, add_special_tokens):
        if add_special_tokens:
            raise AssertionError("Unexpected extra tokenizer markup")
        return [999] if text == "<|im_end|>" else list(text.encode())


def example(question="Was folgt?", answer="Der Satz [1]."):
    return dict(
        messages=[
            dict(role="system", content="Prüfe die Quellen."),
            dict(role="user", content=question),
            dict(role="assistant", content=answer),
        ]
    )


class LeanTrainTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "creator"
        self.folder.mkdir()
        (self.folder / "train.jsonl").write_text(json.dumps(example()) + "\n")
        (self.folder / "validation.jsonl").write_text("")

    def test_chatml_prefix_not_supervised(self):
        row = example(answer="1")
        ids, labels = encode_example(Tokenizer(), row, 512)
        prefix = chatml(row["messages"][:2])
        self.assertTrue(prefix.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n"))
        self.assertEqual(ids, list(prefix.encode()) + [49, 999])
        self.assertEqual(labels, [-100] * len(prefix.encode()) + [49, 999])

    def test_invalid_messages_and_context(self):
        bad = example()
        bad["messages"][1]["role"] = "assistant"
        for row in (bad, {}, example(answer=""), example(answer="<|im_end|>"), example(question="<|im_start|>")):
            with self.subTest(row=row), self.assertRaises(ValueError):
                encode_example(Tokenizer(), row, 512)
        with self.assertRaisesRegex(ValueError, "truncate"):
            encode_example(Tokenizer(), example(), 10)

    def test_role_split_manifest_and_integrity(self):
        files = {
            "creator/" + path.name: dict(
                rows=len(path.read_bytes().splitlines()), sha256=hashlib.sha256(path.read_bytes()).hexdigest()
            )
            for path in self.folder.iterdir()
        }
        manifest = dict(schema="codecompass.role_sft.v1", files=files)
        (self.root / "manifest.json").write_text(json.dumps(manifest))
        splits, info = dataset(self.root, "creator", Tokenizer(), 512)
        self.assertEqual(len(splits["train"]), 1)
        self.assertEqual(splits["validation"], [])
        self.assertEqual(info["train"], files["creator/train.jsonl"])
        (self.folder / "train.jsonl").write_text(json.dumps(example(answer="Nein.")))
        with self.assertRaisesRegex(ValueError, "manifest"):
            dataset(self.root, "creator", Tokenizer(), 512)

    def test_no_prompt_leakage_or_empty_training(self):
        (self.folder / "validation.jsonl").write_text(json.dumps(example(answer="Anderer Text.")))
        with self.assertRaisesRegex(ValueError, "leakage"):
            dataset(self.root, "creator", Tokenizer(), 512)
        (self.folder / "train.jsonl").write_text("")
        with self.assertRaisesRegex(ValueError, "No reviewed"):
            dataset(self.root, "creator", Tokenizer(), 512)
        with self.assertRaisesRegex(ValueError, "Unknown role"):
            dataset(self.root, "../creator", Tokenizer(), 512)

    def test_no_output_reuse_or_online_model(self):
        with self.assertRaises(FileExistsError):
            train(Namespace(output=self.root))
        with self.assertRaisesRegex(ValueError, "local HF"):
            train(Namespace(output=self.root / "adapter", base=self.root / "missing"))
        (self.root / "config.json").write_text('{"model_type":"other"}')
        with self.assertRaisesRegex(ValueError, "Qwen3"):
            train(Namespace(output=self.root / "adapter", base=self.root))
