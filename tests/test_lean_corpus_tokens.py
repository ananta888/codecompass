"""Model-free checks for ordering, exact bytes and token archive invariants."""

import ctypes as ct
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.lean_corpus_tokens import Params, Vocab, corpus, save

try:
    import numpy as np
except ImportError:
    np = None


class MockVocab:
    size = 256

    def tokenize(self, data):
        return np.frombuffer(data, dtype=np.uint8).astype(np.int32)


@unittest.skipIf(np is None, "Offline token extraction needs NumPy")
class CorpusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "z").mkdir()
        (self.root / "z/B.lean").write_bytes("λ\r\n".encode())
        (self.root / "A.lean").write_bytes(b"abc")
        (self.root / "empty.lean").write_bytes(b"")
        (self.root / "ignore.md").write_bytes(b"x")

    def test_file_boundaries_hash_and_archive(self):
        items = corpus(self.root, MockVocab(), 3)
        self.assertEqual(items["paths"].tolist(), ["A.lean", "empty.lean", "z/B.lean"])
        self.assertEqual(items["offsets"].tolist(), [0, 3, 3, 7])
        self.assertEqual(items["offsets"].dtype, np.int64)
        self.assertEqual(items["tokens"].dtype, np.int32)
        data = "abcλ\r\n".encode()
        self.assertEqual(items["tokens"].tolist(), list(data))
        manifest = [[str(n), hashlib.sha256((self.root / n).read_bytes()).hexdigest()] for n in items["paths"]]
        expected = hashlib.sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(items["sha256"], expected)
        dest = self.root / "private.npz"
        save(dest, items)
        self.assertEqual(dest.stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            save(dest, items)

    def test_no_traversal_no_unknown_ids(self):
        with self.assertRaises(ValueError):
            corpus(self.root, MockVocab(), 4)
        bad = MockVocab()
        bad.size = 9
        with self.assertRaises(ValueError):
            corpus(self.root, bad, 3)
        (self.root / "alias.lean").symlink_to(self.root / "A.lean")
        with self.assertRaises(ValueError):
            corpus(self.root, MockVocab(), 4)

    def test_byte_roundtrip_and_special_flags(self):
        vocab = Vocab.__new__(Vocab)
        vocab.model = True
        vocab.vocab = 123

        def encode(ptr, data, length, tokens, n, add, parse):
            self.assertFalse(add or parse)
            ct.cast(tokens, ct.POINTER(ct.c_int32))[0] = 16
            return 1

        def decode(ptr, tokens, n, dest, limit, remove, unparse):
            self.assertFalse(remove or unparse)
            dest.raw = b"foo"
            return 3

        vocab.encode = encode
        vocab.decode = decode
        self.assertEqual(vocab.tokenize(b"foo").tolist(), [16])
        with self.assertRaises(ValueError):
            vocab.tokenize(b"bar")

    def test_abi_guard(self):
        self.assertEqual(Params.vocab_only.offset, 72)
        self.assertEqual(ct.sizeof(Params), 80)
        with self.assertRaises(ValueError):
            Vocab(self.root / "A.lean", self.root / "unopened")
