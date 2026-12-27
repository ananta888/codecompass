"""Cross-check the published role, corpus and benchmark tables."""

import csv
import json
import unittest
import zipfile
from pathlib import Path

from scripts.lean_review_report import load, summarize

DOCS = Path(__file__).resolve().parents[1] / "docs"


class LeanInventory(unittest.TestCase):
    def test_inventory(self):
        with (DOCS / "lean-adapter.csv").open(encoding="utf-8") as f:
            inventory = list(csv.DictReader(f))
        self.assertEqual(len(inventory), 171)
        remaining = {(row["Modell"], row["LoRA"]): row for row in inventory}
        for model in ["dory", "qwen"]:
            with zipfile.ZipFile(DOCS / f"lean-{model}-overlays.zip") as z:
                m = json.loads(z.read("manifest.json"))
            for group, steps in m["domains"].items():
                n = 0
                for step in steps:
                    n += len(step["new_files"])
                    for role, record in step["roles"].items():
                        name = next(
                            k
                            for k in remaining
                            if k[0].lower().split()[0].startswith("nemotron" if model == "dory" else "qwen3-1.")
                            and k[1] == record["file"]
                        )
                        row = remaining.pop(name)
                        self.assertEqual(row["SHA256"], record["sha256"])
                        self.assertEqual(row["Domänen-ID"], group)
                        self.assertEqual(row["Agenten-ID"], role)
                        self.assertEqual(int(row["Lean-Dateien kumuliert"]), n)
        self.assertEqual(list(remaining), [("Qwen3-0.6B BF16", "adapter_model.safetensors")])

    def test_three_arms(self):
        rows = load(DOCS / "lean-review-answers.json")
        standard = summarize(rows)
        warm = summarize([dict(row, alternate=row["warmer"]) for row in rows])
        self.assertEqual(standard["physical"]["calls"], 188)
        self.assertEqual(warm["physical"]["calls"], 185)
        self.assertEqual(standard["fallback"]["selected"], [2])
        for arm, points in [("alternate", 15), ("warmer", 13), ("fallback", 21)]:
            grades = [row["review"][arm]["score"] for row in rows]
            self.assertEqual(sum(g.count("1") for g in grades), points)
            self.assertNotIn("1111", grades)
