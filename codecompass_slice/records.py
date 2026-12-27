"""Map slice analyses onto CodeCompass kernel output records.

This module owns the translation between the slice symbol model and the
kernel's record contract (``_provenance.output_kind`` dispatch in
``ananta_codecompass.graph_output_record_assembler``). It produces only the
two structural layers the slice needs: ``graph_nodes``/``graph_edges``
(structure) and ``semantic_nodes``/``semantic_edges`` (symbol layer).
"""

from __future__ import annotations

from typing import Any

from .manifest import RepositorySnapshot
from .python_symbols import (
    CALL_EDGE_CONFIDENCE,
    CALLS_EDGE_TYPE,
    CHILD_OF_TYPE_EDGE_TYPE,
    PYTHON_LANGUAGE,
    PythonSymbolIndex,
)

GRAPH_NODES_KIND = "graph_nodes"
GRAPH_EDGES_KIND = "graph_edges"
SEMANTIC_NODES_KIND = "semantic_nodes"
SEMANTIC_EDGES_KIND = "semantic_edges"

FILE_ID_PREFIX = "file:"
CONTAINS_EDGE_TYPE = "contains"
IMPORTS_EDGE_TYPE = "imports"

HEURISTIC_ATTR = "heuristic"


def file_node_id(path: str) -> str:
    """Deterministic slice file-node identity: ``file:<relative-path>``."""
    return f"{FILE_ID_PREFIX}{path}"


def build_slice_records(
    snapshot: RepositorySnapshot,
    symbol_index: PythonSymbolIndex,
) -> list[dict[str, Any]]:
    """Build the full, deterministic output-record list for one snapshot."""
    records: list[dict[str, Any]] = []
    records.extend(_file_node_records(snapshot))
    records.extend(_symbol_node_records(symbol_index))
    records.extend(_structural_edge_records(symbol_index))
    records.extend(_semantic_edge_records(symbol_index))
    return records


def _file_node_records(snapshot: RepositorySnapshot) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for snapshot_file in sorted(snapshot.files, key=lambda item: item.path):
        node_id = file_node_id(snapshot_file.path)
        records.append(
            {
                "_provenance": {"output_kind": GRAPH_NODES_KIND},
                "id": node_id,
                "record_id": node_id,
                "kind": "file",
                "name": snapshot_file.path,
                "file": snapshot_file.path,
                "content": f"language={snapshot_file.language}",
                "sha256": snapshot_file.sha256,
            }
        )
    return records


def _symbol_node_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        for symbol in analysis.symbols:
            content = symbol.summary or symbol.signature
            records.append(
                {
                    "_provenance": {"output_kind": GRAPH_NODES_KIND},
                    "id": symbol.symbol_id,
                    "record_id": symbol.symbol_id,
                    "kind": symbol.kind,
                    "name": symbol.name,
                    "file": symbol.file,
                    "content": content[:2000],
                }
            )
            records.append(_semantic_node_record(symbol))
    return records


def _semantic_node_record(symbol: Any) -> dict[str, Any]:
    provenance = {
        "file": symbol.file,
        "language": PYTHON_LANGUAGE,
        "symbol": symbol.name,
        "line_start": symbol.line_start,
        "line_end": symbol.line_end,
    }
    return {
        "_provenance": {"output_kind": SEMANTIC_NODES_KIND},
        "id": symbol.symbol_id,
        "kind": "code_symbol",
        "semantic_kind": symbol.kind,
        "language": PYTHON_LANGUAGE,
        "symbol": symbol.name,
        "file": symbol.file,
        "attributes": {
            "qualified_name": symbol.qualified_name,
            "module": symbol.module,
            "line_start": symbol.line_start,
            "line_end": symbol.line_end,
            "signature": symbol.signature,
        },
        "provenance": provenance,
    }


def _structural_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    records.extend(_contains_edge_records(symbol_index))
    records.extend(_class_method_edge_records(symbol_index))
    records.extend(_import_edge_records(symbol_index))
    records.extend(_call_edge_records(symbol_index))
    records.sort(key=lambda record: (record["source"], record["target"], record["type"]))
    return records


def _contains_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        source_id = file_node_id(file)
        for symbol in analysis.symbols:
            records.append(_graph_edge_record(source_id, symbol.symbol_id, CONTAINS_EDGE_TYPE, 1.0))
    return records


def _class_method_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        class_by_qualified = {
            symbol.qualified_name: symbol.symbol_id
            for symbol in analysis.symbols
            if symbol.kind == "class"
        }
        for symbol in analysis.symbols:
            if symbol.kind != "method":
                continue
            owner_qualified = symbol.qualified_name.rsplit(".", 1)[0]
            owner_id = class_by_qualified.get(owner_qualified)
            if owner_id is None:
                continue
            records.append(_graph_edge_record(owner_id, symbol.symbol_id, CHILD_OF_TYPE_EDGE_TYPE, 1.0))
    return records


def _import_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        source_id = file_node_id(file)
        for imported in analysis.imports:
            target_module = _resolve_import_target(imported.raw_module, symbol_index)
            if target_module is None or target_module == analysis.module:
                continue
            target_file = symbol_index.module_to_file.get(target_module)
            if target_file is None:
                continue
            records.append(_graph_edge_record(source_id, file_node_id(target_file), IMPORTS_EDGE_TYPE, 1.0))
    return records


def _resolve_import_target(raw_module: str, symbol_index: PythonSymbolIndex) -> str | None:
    """Resolve a raw import string to a scanned module (first dotted prefix)."""
    if not raw_module or raw_module.startswith("."):
        return None
    if raw_module in symbol_index.module_to_file:
        return raw_module
    head = raw_module.split(".", 1)[0]
    if head in symbol_index.module_to_file:
        return head
    return None


def _call_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for source_file in sorted(symbol_index.call_edges_by_file):
        for edge in symbol_index.call_edges_by_file[source_file]:
            if edge.source_symbol_id == edge.target_symbol_id:
                continue
            records.append(
                _graph_edge_record(
                    edge.source_symbol_id,
                    edge.target_symbol_id,
                    CALLS_EDGE_TYPE,
                    CALL_EDGE_CONFIDENCE,
                    heuristic=True,
                )
            )
    return records


def _semantic_edge_records(symbol_index: PythonSymbolIndex) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        symbol_by_id = {symbol.symbol_id: symbol for symbol in analysis.symbols}
        for edge in symbol_index.call_edges_by_file.get(file, ()):
            if edge.source_symbol_id == edge.target_symbol_id:
                continue
            symbol = symbol_by_id.get(edge.source_symbol_id)
            records.append(
                {
                    "_provenance": {"output_kind": SEMANTIC_EDGES_KIND},
                    "source": edge.source_symbol_id,
                    "target": edge.target_symbol_id,
                    "edge_type": CALLS_EDGE_TYPE,
                    "confidence": CALL_EDGE_CONFIDENCE,
                    "attributes": {
                        HEURISTIC_ATTR: True,
                        "resolved_via": edge.resolved_via,
                        "line": edge.line,
                        "file": symbol.file if symbol else file,
                    },
                    "provenance": {"file": symbol.file if symbol else file},
                }
            )
    for file in sorted(symbol_index.modules_by_file):
        analysis = symbol_index.modules_by_file[file]
        class_by_qualified = {
            symbol.qualified_name: symbol.symbol_id
            for symbol in analysis.symbols
            if symbol.kind == "class"
        }
        for symbol in analysis.symbols:
            if symbol.kind != "method":
                continue
            owner_id = class_by_qualified.get(symbol.qualified_name.rsplit(".", 1)[0])
            if owner_id is None:
                continue
            records.append(
                {
                    "_provenance": {"output_kind": SEMANTIC_EDGES_KIND},
                    "source": owner_id,
                    "target": symbol.symbol_id,
                    "edge_type": CHILD_OF_TYPE_EDGE_TYPE,
                    "confidence": 1.0,
                    "attributes": {"file": symbol.file, "line": symbol.line_start},
                    "provenance": {"file": symbol.file},
                }
            )
    return records


def _graph_edge_record(
    source_id: str,
    target_id: str,
    edge_type: str,
    confidence: float,
    *,
    heuristic: bool = False,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "_provenance": {"output_kind": GRAPH_EDGES_KIND},
        "source": source_id,
        "target": target_id,
        "type": edge_type,
        "confidence": confidence,
        "directed": True,
    }
    if heuristic:
        record["heuristic"] = True
    return record
