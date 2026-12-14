#!/usr/bin/env python3
"""Run the CodeCompass slice test suite (stdlib unittest, pytest-compatible).

The suite is fully headless and self-contained: no network, no pinned host
dependencies, no interactive gates. Run from anywhere; the repository root is
inserted into ``sys.path`` automatically.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    argv = list(argv if argv is not None else sys.argv[1:])
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    verbosity = 2 if "-v" in argv else 1
    loader = unittest.TestLoader()
    suite = loader.discover(start_dir=str(repo_root / "tests"), top_level_dir=str(repo_root))
    result = unittest.TextTestRunner(verbosity=verbosity).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
