import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from codecompass_slice.lean_slots import ROLES, _routes
from scripts.lean_overlays import (
    DOMAINS,
    NOTICES,
    ROOT,
    ZIP_HASH,
    check_base,
    check_entries,
    load,
    package,
    routes,
    sha,
    stage,
    validate_tensor,
)


class OverlayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packs = {m: load(ROOT / "docs" / f"lean-{m}-overlays.zip", m) for m in ZIP_HASH}

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_published_bundles_and_reproduction(self):
        for m, (files, manifest) in self.packs.items():
            folder = self.root / m
            folder.mkdir()
            self.assertEqual(len([s for s in files if s.endswith(".gguf")]), 85)
            self.assertEqual(manifest["files"], 794)
            for name, data in files.items():
                if name in NOTICES or name == "LICENSE.OpenMDW-1.1":
                    (self.root / name).write_bytes(data)
                elif name != "ORIGIN.txt":
                    (folder / name).write_bytes(data)
            self.assertEqual(sha(package(folder, self.root, m, self.root / "LICENSE.OpenMDW-1.1")), ZIP_HASH[m])

    def test_staging_and_routes(self):
        for m, (files, report) in self.packs.items():
            mapping = _routes(19311, routes(m, 19311))
            self.assertEqual(tuple(mapping), ROLES)
            for group in (*DOMAINS, "all"):
                step = 1 if group == "all" else 2
                folder = self.root / f"{m}-{group}"
                folder.mkdir()
                flags = stage(files, folder, group, step)
                self.assertEqual(flags[:2], ["--lora-init-without-apply", "--lora-scaled"])
                for i, (r, item) in enumerate(zip(ROLES, flags[-1].split(","), strict=True)):
                    self.assertEqual(mapping[r]["lora"], i)
                    self.assertEqual(mapping[r]["template"], report["arch"])
                    self.assertEqual(item, str(folder / (r + ".gguf")) + ":0")
                    self.assertEqual((folder / (r + ".gguf")).read_bytes(), files[f"{group}-{step}-{r}.gguf"])
        for group, step in [("all", 2), ("../", 1), ("analytic", 3)]:
            with self.assertRaises(ValueError):
                stage(files, self.root, group, step)

    def test_corrupted_entries(self):
        files, _ = self.packs["qwen"]
        name = "all-1-creator"
        raw = files[name + ".gguf"]
        for bad in [raw[:-2], raw[:-2] + b"\x00\x7c", raw[:-2] + b"\x00\x7e", bytes(len(raw))]:
            with self.assertRaises(ValueError):
                validate_tensor(bad, "qwen", name)
        with self.assertRaises(ValueError):
            validate_tensor(raw, "dory", name)
        with self.assertRaises(ValueError):
            check_entries({**files, "analytic-1-creator.gguf": raw}, "qwen")

    def test_unsafe_archive_and_base(self):
        path = self.root / "wrong.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../outside", b"unsafe")
        with self.assertRaisesRegex(ValueError, "bundle hash"):
            load(path, "qwen")
        with patch.dict(ZIP_HASH, qwen=sha(path.read_bytes())):
            with self.assertRaisesRegex(ValueError, "unsafe"):
                load(path, "qwen")
        with self.assertRaises(ValueError):
            check_base(path, "qwen")
        if os.name != "nt":
            link = self.root / "alias.zip"
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                load(link, "qwen")
