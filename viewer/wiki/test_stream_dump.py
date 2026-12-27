import bz2
import gzip
import hashlib
import io
import json
import sqlite3
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from index import build, export
from install_dump import install
from portable import pack
from prepare_math import plan, validate
from stream_dump import Stream, block, extract


class Response(io.BytesIO):
    status = 206
    headers = {"Content-Range": "bytes 0-2/5"}


class StreamTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = bz2.compress(
            """<mediawiki xml:lang="de"><page><title>Kategorie:Beispiel</title><ns>14</ns>
        <revision><id>11</id><text>[[Kategorie:Mathematik]]</text></revision></page>
        <page><title>Seite A</title><ns>0</ns><revision><id>31</id><text>Ohne Formel [[Alias B]] [[Kategorie:Beispiel]]</text></revision></page>
        <page><title>Alias B</title><ns>0</ns><redirect title="B"/><revision><id>8</id><text/></revision></page>
        <page><title>B</title><ns>0</ns><revision><id>7</id><text>&lt;math&gt;x+2&lt;/math&gt; [[Kategorie:Mathematik]]</text></revision></page>
        <page><title>C</title><ns>0</ns><revision><id>9</id><text>&lt;math&gt;y&lt;/math&gt; [[Kategorie:Physik]]</text></revision></page>
        </mediawiki>""".encode()
        )
        self.sha = hashlib.sha256(self.raw).hexdigest()

    def fetch(self, url, a, b, size):
        return self.raw[a : b + 1]

    def test_partial_reads(self):
        with patch("stream_dump.block", self.fetch), Stream("test", len(self.raw), self.sha, chunk=88) as f:
            self.assertEqual(b"".join(iter(lambda: f.read(13), b"")), self.raw)

    def test_bad_range(self):
        with patch("stream_dump.urlopen", return_value=Response(b"abc")), patch("stream_dump.time.sleep"):
            with self.assertRaises(ValueError):
                block("https://example.org/", 1, 3, 5)

    def test_bad_digest(self):
        with patch("stream_dump.block", self.fetch), self.assertRaises(ValueError):
            extract(("test", len(self.raw), "0" * 64, self.root, None))
        self.assertFalse(list(self.root.glob("*.verified.json")))

    def test_all_articles_and_redirect(self):
        args = ("test", len(self.raw), self.sha)
        with patch("stream_dump.block", self.fetch):
            info = extract((*args, self.root, None))
            self.assertEqual(info["articles"], 2)
            paths, chosen, levels = plan(self.root, {"test": args[1:]}, 10, [])
            self.assertEqual(levels["Beispiel"], 1)
            final = self.root / "exact"
            final.mkdir()
            extract((*args, final, chosen))
            with patch("stream_dump.block", side_effect=AssertionError("should reuse validated part")):
                extract((*args, final, chosen))
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            stats = build(db, list(final.glob("*.jsonl.gz")), discovery_paths=paths)
            self.assertEqual(stats["read"], 2)
            self.assertEqual(stats["count"], 2)
            self.assertEqual(db.execute("select * from edges").fetchall(), [("Seite A", "B")])
            out = self.root / "result"
            m = export(db, out, stats, 1, "test")
            validate(out, m)
            bundle = self.root / "wiki.ccwiki"
            pack(out, bundle)
            raw = bundle.read_bytes()
            stage = self.root / "stage"
            link = self.root / "current"
            digest = hashlib.sha256(raw).hexdigest()
            with self.assertRaises(ValueError):
                install(bundle, stage, "0" * 64)
            with self.assertRaises(ValueError):
                install(bundle, stage, digest, link)
            self.assertFalse(link.exists())
            self.assertEqual(install(bundle, stage, digest), 2)
            validate(stage, m)
            self.assertEqual(raw[:8], b"CCWIKI1\n")
            base = 12 + struct.unpack("<I", raw[8:12])[0]
            header = json.loads(raw[12:base])
            for shard in reversed(header["shards"]):
                offset = base + shard["offset"]
                payload = gzip.decompress(raw[offset : offset + shard["compressed"]])
                self.assertEqual(len(payload), shard["bytes"])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), shard["sha256"])
            with self.assertRaises(FileExistsError):
                pack(out, bundle)
            (out / m["shards"][0]["file"]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                validate(out, m)
