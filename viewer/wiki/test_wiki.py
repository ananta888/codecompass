"""No network or third party packages required."""

import bz2
import gzip
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import provision
from index import build, clean, export, revision
from query import query


def page(title, num, text, ns=0):
    return (
        f"<page><title>{title}</title><ns>{ns}</ns><id>88</id>"
        f"<revision><id>{num}</id><text>{text}</text></revision></page>"
    )


class TestIndex(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_namespace_category_cycle_redirect_and_export(self):
        body = page("Parabel", 1, "Vorversion [[Kategorie:Geometrie]]")
        body += page(
            "Parabel",
            2,
            "Quadratik [[Achse|A]] {{Test}} &lt;ref&gt;Geheim&lt;/ref&gt;\n"
            "== Beispiel ==\nBeispieltext [[Kategorie:Geometrie|P]]\n== Literatur ==\nNicht übernehmen",
        )
        body += page("Achse", 3, "#WEITERLEITUNG [[Gerade#Beispiele]]")
        body += page("Gerade", 4, "Menge [[Kategorie:Mathematik]]")
        body += page("Kultur", 5, "Haus &lt;!--[[Kategorie:Mathematik]]--&gt;")
        body += page("Kategorie:Geometrie", 6, "[[Kategorie:Mathematik]]", 14)
        body += page("Kategorie:Mathematik", 7, "[[Kategorie:Geometrie]]", 14)
        body += page("Diskussion:Test", 8, "Beispiel [[Kategorie:Geometrie]]", 1)
        path = self.root / "de.xml.bz2"
        xml = (
            '<mediawiki xmlns="urn:wiki" xml:lang="de"><siteinfo><dbname>dewiki</dbname></siteinfo>'
            + body
            + "</mediawiki>"
        )
        path.write_bytes(bz2.compress(xml[:80].encode()) + bz2.compress(xml[80:].encode()))
        stats = build(self.db, [path])
        self.assertEqual(stats, dict(count=2, sections=3, edges=1, categories=2, read=4))
        manifest = export(self.db, self.root, stats, 1, "sample")
        self.assertEqual(manifest["titles"], {"Gerade": 0, "Parabel": 1})
        for shard in manifest["shards"]:
            raw = (self.root / shard["file"]).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), shard["sha256"])
        data = json.loads((self.root / "part-00001.json").read_bytes())["articles"][0]
        self.assertEqual(data["url"], "https://de.wikipedia.org/w/index.php?oldid=2")
        self.assertEqual(data["links"], ["Gerade"])
        self.assertEqual(
            data["sections"],
            [{"heading": "Einleitung", "text": "Quadratik A"}, {"heading": "Beispiel", "text": "Beispieltext"}],
        )
        results = query(self.db, 'Quadratik!"', 5)
        self.assertEqual([x["title"] for x in results], ["Parabel", "Gerade"])
        self.assertEqual(results[1]["via"], "Parabel")
        self.assertEqual(results[1]["license"], "CC BY-SA 4.0")

    def test_jsonl_multiple_files_and_limits(self):
        paths = []
        for i, obj in enumerate(
            [
                {
                    "title": "A",
                    "revision": "123",
                    "sections": [{"heading": "Test", "text": "Satz. " * 200}],
                    "links": ["B", "B", "A"],
                },
                {"title": "B", "url": "https://de.wikipedia.org/w/index.php?oldid=555", "text": "Ziel"},
                {"title": "C", "revision": 56, "text": "{{Leer}}"},
            ]
        ):
            path = self.root / f"p{i}.jsonl.gz"
            path.write_bytes(gzip.compress(json.dumps(obj).encode()))
            paths.append(path)
        stats = build(self.db, paths, limit=120, all_pages=True)
        self.assertEqual(stats["empty"], 1)
        self.assertEqual(stats["count"], 2)
        self.assertEqual(stats["edges"], 1)
        self.assertLessEqual(self.db.execute("SELECT max(length(body)) FROM search").fetchone()[0], 120)
        self.assertFalse(query(self.db, "*", 5))

    def test_missing_and_conflicting_revisions(self):
        for row in [
            {},
            {"revision": "oops"},
            {"revision": "0"},
            {"url": "https://example.com/?oldid=2"},
            {"url": "https://de.wikipedia.org/w/index.php?oldid=2", "revision": "3"},
        ]:
            with self.assertRaises(ValueError):
                revision({"title": "Test", **row})

    def test_math_tags_and_templates(self):
        self.assertEqual(clean("{{Hinweis}} <math>x<y>z {{a}}</math>"), "x<y>z {{a}}")

    def test_exclude_and_depth(self):
        path = self.root / "cats.jsonl"
        pages = [
            {"title": "A", "revision": "123", "categories": ["Mathematik"], "text": "Text"},
            {"title": "B", "revision": "124", "categories": ["Algebra"], "text": "Text"},
            {"title": "Kategorie:Algebra", "revision": "125", "categories": ["Mathematik"]},
        ]
        path.write_text("\n".join(map(json.dumps, pages)))
        for kwargs, count in [({"depth": 0}, 1), ({"exclude": ["Algebra"]}, 1), ({}, 2)]:
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            self.assertEqual(build(db, [path], **kwargs)["count"], count)

    def test_operator_verified_publish_and_rollback(self):
        day = "2026-12-01"
        name = f"dewiki-{day}-p1p100.xml.bz2"
        content = "".join(page(f"T{n}", n, f"[[T{n + 1}]] [[Kategorie:Mathematik]]") for n in range(1, 101))
        blob = bz2.compress(f"<mediawiki>{content}</mediawiki>".encode())

        def fixture(url):
            if url.endswith("/dewiki/"):
                return f'<a href="{day}/">Export</a>'
            if url.endswith("SHA256SUMS"):
                return hashlib.sha256(blob).hexdigest() + "  " + name
            return f'<a href="{name}">Archive</a> 01-Dec-2026 10:50  {len(blob)}'

        dest = self.root / "public/current"
        args = Namespace(
            work=self.root / "private", publish=dest, snapshot=None, low_disk=True, apply=True, depth=3, exclude=[]
        )
        with patch.object(provision, "metadata", fixture), patch.object(provision, "preflight", return_value=[]):
            with patch.object(provision, "request", side_effect=lambda url: io.BytesIO(blob)) as fetch:
                provision.provision(args)
                self.assertEqual(fetch.call_count, 2)
            previous = dest.resolve()
            self.assertTrue(dest.is_symlink())
            self.assertEqual(json.loads((dest / "manifest.json").read_bytes())["count"], 100)
            with patch.object(provision, "request", side_effect=lambda url: io.BytesIO(b"X" + blob[1:])):
                with self.assertRaisesRegex(ValueError, "Download mismatch"):
                    provision.provision(args)
            self.assertEqual(dest.resolve(), previous)
            self.assertEqual(list(args.work.iterdir()), [])
            with patch.object(provision, "preflight", return_value=[{"required": 1, "available": 0}]):
                with self.assertRaisesRegex(RuntimeError, "Insufficient space"):
                    provision.provision(args)
            self.assertEqual(dest.resolve(), previous)

    def test_operator_rejects_bad_metadata(self):
        with patch.object(provision, "metadata", return_value="oops"):
            with self.assertRaises(ValueError):
                provision.catalog("2026-12-01")
            with self.assertRaises(ValueError):
                provision.catalog("../")

    def test_require_math_or_curated(self):
        path = self.root / "x.jsonl"
        path.write_text('{"title":"Test","revision":1,"text":"Text"}')
        with self.assertRaisesRegex(ValueError, "No matching"):
            build(self.db, [path])


if __name__ == "__main__":
    unittest.main()
