import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import lean_verdict_blocks as b


def fixture():
    files = {}
    for split, size in b.SIZES.items():
        rows = []
        for i in range(size // 3):
            name = f"lemma_{split}_{i}"
            text = f"lemma {name} : True := trivial"
            for label in range(3):
                rows.append(
                    dict(
                        id=f"secret_{name}_{label}",
                        file=f"{name}.lean",
                        file_sha256=f"hash_{name}",
                        domain=f"hidden_{split}",
                        name=name,
                        line=1,
                        label=label,
                        source=None if label == 2 else text,
                        proposal=text if label else text.replace(name, name[:-1] + "z"),
                    )
                )
        files[split] = rows
    return files


class Blocks(unittest.TestCase):
    def test_isolation(self):
        b.guard(fixture())
        for field in ("file", "file_sha256", "domain", "id", "name"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = fixture()
                for r in data["test"]:
                    r[field] = data["train1"][0][field]
                b.guard(data)

    def test_contrasts(self):
        for changes in ({"label": 1}, {"source": None}, {"proposal": "bad"}, {"line": 2}, {"label": False}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                data = fixture()
                data["train1"][0].update(changes)
                b.guard(data)
        with self.assertRaises(ValueError):
            data = fixture()
            del data["validation"]
            b.guard(data)

    def test_only_text_in_prompt(self):
        row = fixture()["train1"][0]
        msg = b.controls([row])[0][3]
        prompt = json.dumps(msg)
        self.assertIn(row["proposal"], prompt)
        self.assertIn(row["source"], prompt)
        for k in ("domain", "file", "id", "file_sha256"):
            self.assertNotIn(row[k], prompt)
        self.assertEqual(msg, b.controls([dict(row, label=2)])[0][3])

    def test_selection(self):
        self.assertEqual(b.choose(dict(previous=1, train1=1, train2=2)), "previous")
        self.assertEqual(b.choose(dict(previous=1, train1=1, train2=0.5)), "train2")
        for losses in ({}, {"invalid": float("nan")}):
            with self.assertRaises(ValueError):
                b.choose(losses)

    def test_both_baselines(self):
        good = dict(fewer_false_negatives_without_tradeoff=True, introduced=1, fixed=2)
        self.assertTrue(b.approved([good, good]))
        self.assertFalse(b.approved([good]))
        self.assertFalse(b.approved([good, dict(good, introduced=3)]))
        self.assertFalse(b.approved([dict(good, fewer_false_negatives_without_tradeoff=False), good]))

    def test_resume_pin(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "adapter_model.safetensors").write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "Wrong previous"):
                b.run(root, root, root, root)
