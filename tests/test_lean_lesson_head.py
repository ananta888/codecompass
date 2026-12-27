import importlib.util
import unittest
from pathlib import Path

from scripts.lean_block_data import examples
from scripts.lean_lesson_head import apply_head


class LessonTest(unittest.TestCase):
    def test_bundled_examples(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        lessons = (docs / "lean-lessons.md").read_text(encoding="utf-8")
        self.assertEqual(lessons.count("## "), 12)
        self.assertEqual(lessons.count("<summary>"), 12)
        src = (docs / "lean-lessons.lean").read_text(encoding="utf-8")
        self.assertEqual(src.count("\ntheorem "), 19)
        self.assertNotIn("sorry", src)

    def test_no_silent_small_dataset(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                dict(examples(Path(d)))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "optional numpy")
    def test_sparse(self):
        import numpy as np

        a = dict(model="q", scale=2, A=np.eye(2), B=np.ones((2, 2)), columns=np.array([1, 3]))
        base = np.arange(4, dtype=np.float32)
        x = np.array([2, 4])
        np.testing.assert_array_equal(apply_head(base, x, a, "q"), [0, 4, 2, 6])
        np.testing.assert_array_equal(base, np.arange(4))
        with self.assertRaises(ValueError):
            apply_head(base, x, a, "d")
        with self.assertRaises(ValueError):
            apply_head(base, x, dict(a, columns=np.array([2, 2])), "q")
