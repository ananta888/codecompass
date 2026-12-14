"""Vendored minimal subset of the Ananta shared-kernel contracts.

This package intentionally ships only the contract modules the CodeCompass
graph core imports (see ``reports/slice-boundary-baseline.txt`` and the LOK-44
report). Inside the Ananta host repository the host-level ``ananta_contracts``
package takes precedence on ``sys.path``; this vendored copy exists so the
repository is importable and testable standalone. Keep the two modules
byte-identical to their Ananta originals (parity is checked by
``scripts/check_slice_boundaries.py`` when an Ananta tree is discoverable and
by ``tests/test_contracts_vendored.py`` constant snapshots otherwise).
"""

from __future__ import annotations

__all__: list[str] = []
