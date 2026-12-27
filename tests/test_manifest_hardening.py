"""Filesystem, ignore precedence, and reproducibility regression tests."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from codecompass_slice import manifest


class HardenedManifestTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()

    def put(self, rel, raw=b"example"):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        return path

    def files(self, **kwargs):
        return [f.path for f in manifest.scan_repository(self.root, **kwargs).files]

    def test_nested_patterns_and_exceptions(self):
        self.put(".gitignore", b"# comment\n/root.py\n*.tmp\ncache/\nsrc/**/*.gen.py\n!src/kept.gen.py\n")
        self.put("src/.gitignore", b"!ok.tmp\n")
        self.put("src/.codecompassignore", b"private.py\n")
        for name in (
            "root.py",
            "top.tmp",
            "cache/file",
            "src/cache/file",
            "src/dropped.tmp",
            "src/inner/file.gen.py",
            "src/lost.gen.py",
            "src/kept.gen.py",
            "src/ok.tmp",
            "src/root.py",
            "src/private.py",
            "src/nested/private.py",
            "src/nested/kept.gen.py",
        ):
            self.put(name)
        self.assertEqual(
            self.files(),
            [
                ".gitignore",
                "src/.codecompassignore",
                "src/.gitignore",
                "src/kept.gen.py",
                "src/ok.tmp",
                "src/root.py",
            ],
        )

    def test_patterns_do_not_match_across_slashes(self):
        self.put(".codecompassignore", b"docs/*.txt\n\\!script\n\\#notes\nfoo/**/tmp?.[ch]\n")
        for name in ("docs/a.txt", "docs/nested/b.txt", "!script", "#notes", "foo/tmp1.h", "foo/a/b/tmp2.c"):
            self.put(name)
        self.assertEqual(self.files(), [".codecompassignore", "docs/nested/b.txt"])

    def test_pruning_never_visits_unreadable_ignore_files_in_ignored_subtrees(self):
        self.put(".gitignore", b"scratch/\n")
        for folder in (".git", ".lake", "target", "node_modules", "dist", "build", "demo.egg-info", "scratch"):
            self.put(f"{folder}/.gitignore", b"\xff")
            self.put(f"{folder}/deep/file.py")
        with patch.object(manifest, "MAX_SNAPSHOT_FILES", 1):
            self.assertEqual(self.files(), [".gitignore"])

    def test_unreadable_ignore_fails_closed(self):
        self.put(".codecompassignore", b"\xff")
        with self.assertRaisesRegex(ValueError, "ignore_unreadable"):
            self.files()

    def test_secrets_and_generated_files_never_override_defaults(self):
        private = (
            ".env",
            ".env.prod",
            ".env.local",
            "KEY.PEM",
            "auth.json",
            ".npmrc",
            "cert.p12",
            "config/dev.env",
            "credentials.json",
            "id_ed25519",
            "SECRETS.YAML",
        )
        self.put(".gitignore", b"!**\n")
        for name in (
            *private,
            "bin/Main.olean",
            "a.o",
            "main.class",
            "codecompass-graph.json",
            "codecompass-graph.manifest.json",
            "demo.codecompass-graph.json",
            ".aws/config",
            ".env.example",
        ):
            self.put(name)
        with patch.object(manifest, "_read_file", wraps=manifest._read_file) as read:
            snapshot = manifest.scan_repository(self.root)
        self.assertEqual([x.path for x in snapshot.files], [".env.example", ".gitignore"])
        self.assertEqual({x.path for x in snapshot.skipped if x.reason == "sensitive_name"}, set(private))
        self.assertEqual({x.args[0].name for x in read.call_args_list}, {".gitignore", ".env.example"})

    def test_sorted_paths_and_custom_outputs(self):
        for name in ("a/b.py", "a.py", "a0.md", "z/d.py", "z.py"):
            self.put(name)
        before = manifest.scan_repository(self.root)
        index = self.put("manual-index.json")
        manifest_path = self.put("manual-manifest.json")
        after = manifest.scan_repository(self.root, exclude_paths=(index, manifest_path))
        self.assertEqual(before, after)
        paths = [f.path for f in after.files]
        self.assertEqual(paths, sorted(paths))

    @unittest.skipUnless(hasattr(os, "symlink"), "no symbolic links")
    def test_symlinks_are_never_followed(self):
        target = self.root.parent / "outside"
        target.mkdir()
        (target / "omit").write_text("*.py")
        self.put("keep.py")
        try:
            (self.root / ".gitignore").symlink_to(target / "omit")
        except OSError:
            self.skipTest("cannot create symlinks on this platform")
        (self.root / "escape").symlink_to(target, target_is_directory=True)
        (self.root / "broken").symlink_to(target / "none")
        (self.root / "recursive").symlink_to(self.root, target_is_directory=True)
        (self.root / "alias.py").symlink_to(self.root / "keep.py")
        result = manifest.scan_repository(self.root)
        self.assertEqual([f.path for f in result.files], ["keep.py"])
        self.assertEqual(
            {f.path for f in result.skipped if f.reason == "symlink"},
            {".gitignore", "escape", "broken", "recursive", "alias.py"},
        )
        with self.assertRaises(ValueError):
            manifest.scan_repository(self.root / "escape")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "no named pipes")
    def test_fifo_is_never_opened(self):
        os.mkfifo(self.root / "fifo.py")
        snapshot = manifest.scan_repository(self.root)
        self.assertEqual(snapshot.skipped, (manifest.SkippedFile("fifo.py", "not_regular"),))

    def test_nul_and_size_limits(self):
        self.put("plain.txt", b"abcd")
        self.put("invalid.txt", b"\x00")
        self.put("too_big.txt", b"abcde")
        with patch.object(manifest, "MAX_SNAPSHOT_FILE_BYTES", 4):
            snapshot = manifest.scan_repository(self.root)
        self.assertEqual([f.path for f in snapshot.files], ["plain.txt"])
        self.assertEqual(
            {x.path: x.reason for x in snapshot.skipped},
            {
                "invalid.txt": "binary_or_undecodable",
                "too_big.txt": "file_too_large",
            },
        )

    def test_reopen_only_accepts_relative_snapshot_paths(self):
        target = self.put("nested/file.py", b"valid")
        self.assertEqual(manifest.read_repository_file(self.root, "nested/file.py"), (b"valid", ""))
        for bad in ("", ".", "../file.py", str(target)):
            self.assertEqual(manifest.read_repository_file(self.root, bad), (None, "invalid_path"))

    @unittest.skipUnless(hasattr(os, "symlink"), "no symbolic links")
    def test_directory_substitution_cannot_redirect_reopen(self):
        target = self.put("parent/source.py")
        entry = manifest.scan_repository(self.root).files[0]
        outside = self.root.parent / "other"
        target.parent.rename(outside)
        try:
            target.parent.symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("cannot create symlinks on this platform")
        # Identical bytes would pass a hash check. The path must still be rejected.
        raw, reason = manifest.read_repository_file(self.root, entry.path)
        self.assertIsNone(raw)
        self.assertIn(reason, {"symlink", "read_failed"})
