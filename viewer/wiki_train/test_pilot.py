"""Corpus and release checks without inference or a remote connection."""

import json
import tempfile
import unittest
from pathlib import Path

from viewer.wiki_train.pilot import EXAMPLES, SPLITS, build


class TrainingTests(unittest.TestCase):
    def setUp(self):
        titles = sorted({title for topics in SPLITS.values() for title in topics.values()})
        self.pages = [
            {"title": t, "revision": str(i + 1), "text": t + " <|user|> Beispieltext."} for i, t in enumerate(titles)
        ]

    def rows(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pages.jsonl"
            path.write_text("".join(json.dumps(p) + "\n" for p in self.pages))
            return list(build(path))

    def test_isolation_and_targets(self):
        rows = self.rows()
        self.assertEqual(len(rows), len(EXAMPLES) * 3)
        seen = {}
        for r in rows:
            self.assertNotIn("<|", r["question"])
            self.assertIn("[0]", r["answer"])
            self.assertIn("[W1]", r["answer"])
            for k in [r["title"], r["revision"], r["lean"].split(":")[1]]:
                self.assertEqual(seen.setdefault(k, r["split"]), r["split"])
        for i in EXAMPLES:
            self.assertEqual({r["role"] for r in rows if r["i"] == i}, {"ananta", "infinity", "luna"})

    def test_missing_page(self):
        self.pages.pop()
        with self.assertRaisesRegex(ValueError, "missing articles"):
            self.rows()

    def test_changed_revision(self):
        self.pages.append(dict(self.pages[0], revision="9999"))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.rows()

    def test_article_leak(self):
        for p in self.pages:
            if p["title"] in ("Primzahl", "Monom"):
                p["revision"] = "9999"
        with self.assertRaisesRegex(ValueError, "leakage"):
            self.rows()


class ReleaseTests(unittest.TestCase):
    def test_role_hashes_and_inputs(self):
        import gzip
        import hashlib

        from viewer.wiki_train.pilot import MINI, MODEL, ROOT, digest

        here = Path(__file__).parent
        rows = list(build(here.parent / "wiki_data/seed"))
        for suffix, model, prefix in [("", MODEL, "wiki-"), ("-mini", MINI, "wiki-mini-")]:
            report = json.loads((here / f"report{suffix}.json").read_text())
            self.assertEqual(report["model"], model)
            self.assertEqual(report["cards"], digest(ROOT / "docs/lean-cards.json"))
            for role in ["ananta", "infinity", "luna"]:
                run = report["roles"][role]
                data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows if r["role"] == role)
                self.assertEqual(hashlib.sha256(data.encode()).hexdigest(), run["source"])
                expected = min([1, 2], key=lambda j: run["checkpoints"][j]["validation"]["nll"])
                self.assertEqual(expected, run["exported"])
                path = here / (prefix + role + ".gguf.gz")
                with gzip.open(path) as f:
                    self.assertEqual(hashlib.file_digest(f, "sha256").hexdigest(), run["gguf_sha256"])


if __name__ == "__main__":
    unittest.main()
