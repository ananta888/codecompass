"""Static Ananta integration inventory. No extraction, imports, network, or project execution."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

REVISION = "a4c8b17e977c7e9e0abaa06d3e428cc8dde302a0"
ARCHIVE = "8e2694008d2b14abc80e69e56037cf443098bc0c6d6ebea47401ded481d5a2b7"
A = "agent/services/"
W = "worker/retrieval/"
SERVICE = A + "codecompass_agentic_retrieval_service"
TOOLS = A + "tools/codecompass_tools"
# Queries intentionally match static syntax, not comments or import side effects.
PROBES = {
    "http": [
        ("agent/bootstrap/routes", "call", "app.register_blueprint(codecompass_retrieve_bp)"),
        ("agent/routes/codecompass_retrieve", "literal", "/api/codecompass/retrieve"),
        ("agent/routes/codecompass_retrieve", "invoke", "get_codecompass_agentic_retrieval_service().retrieve"),
    ],
    "mcp": [
        (A + "mcp_registry_service", "literal", "codecompass.retrieve"),
        (A + "mcp_tool_handlers", "literal", "codecompass.retrieve"),
        (A + "mcp_tool_handlers", "invoke", "get_codecompass_agentic_retrieval_service().retrieve_from_tool_args"),
    ],
    "worker": [
        ("agent/bootstrap/codecompass_worker_tools", "define", "initialize_codecompass_worker_tools"),
        (A + "tools/__init__", "invoke", "_guard_codecompass_authority"),
        (A + "tools/__init__", "literal", "codecompass.search"),
        (A + "tools/__init__", "literal", "codecompass.retrieve"),
        (TOOLS, "invoke", "get_codecompass_agentic_retrieval_service().retrieve_from_tool_args"),
    ],
    "orchestration": [
        (SERVICE, "call", "CodeCompassAgenticRetrievalService()"),
        (SERVICE, "invoke", "self._retrieve_validated"),
        (SERVICE, "invoke", "self._resolve_scope"),
        (SERVICE, "invoke", "self._planner.plan"),
        (A + "codecompass_agentic_retrieval_planner", "invoke", "self._auto_or_explicit"),
        (SERVICE, "invoke", "self._search_signal"),
        (SERVICE, "invoke", "self._hybrid.retrieve"),
        (SERVICE, "invoke", "self._hit_matches_scope"),
        (SERVICE, "invoke", "self._budget_evidence"),
    ],
    "exact": [
        (SERVICE, "invoke", "get_knowledge_index_retrieval_service().search_records"),
        (A + "knowledge_index_retrieval_service", "invoke", "self._ranking.score_record"),
    ],
    "graph": [
        (SERVICE, "invoke", "get_codecompass_scoped_graph_search_service().search"),
        (A + "codecompass_scoped_graph_search_service", "invoke", "resolve_codecompass_graph_store"),
        (A + "codecompass_scoped_graph_search_service", "invoke", "self._rank_and_expand"),
    ],
    "vector": [
        (SERVICE, "empty_default", "_default_vector_search"),
        (W + "vector_store_factory", "literal", "QdrantVectorStore"),
        (W + "qdrant_vector_store", "invoke", "self._client.query_points"),
    ],
    "fusion": [
        (W + "retrieval_service", "invoke", "merge_rank_candidates"),
        (W + "ranking", "define", "merge_rank_candidates"),
        (W + "retrieval_service", "invoke", "self._reranker.rerank"),
    ],
    "sira": [
        (W + "sira/channel_provider", "invoke", "self._baseline.search"),
        (W + "sira/channel_provider", "invoke", "self._sira.retrieve"),
        (W + "sira/service", "invoke", "SiraHybridAdapter.adapt"),
        (W + "sira/hybrid_adapter", "define", "adapt"),
    ],
    "source_policy": [
        (A + "retrieval_profile_service", "define", "resolve_profile"),
        (A + "retrieval_profile_service", "define", "_build_source_policy"),
        (A + "retrieval_source_contract", "define", "resolve_source_selection_policy"),
        (A + "retrieval_source_contract", "define", "resolve_source_identity"),
        (A + "retrieval_source_contract", "define", "build_citation"),
    ],
    "wiki": [
        (A + "wiki_retrieval_index_service", "invoke", "merge_wiki_hybrid_results"),
        (W + "wiki_hybrid_engine", "define", "merge_wiki_hybrid_results"),
    ],
    "ranking": [
        (A + "rag_service", "invoke", "get_codecompass_hybrid_source_ranking_service().rank"),
        ("agent/hybrid_orchestrator", "invoke", "get_codecompass_hybrid_source_ranking_service().rank"),
        (A + "codecompass_hybrid_source_ranking_service", "invoke", "UniversalSourceRanker"),
        (A + "codecompass_hybrid_source_ranking_service", "invoke", "self._ranker.rank"),
        ("ananta_codecompass/ranking/universal", "define", "rank"),
    ],
}
PROBES["authorization"] = [
    ("agent/routes/codecompass_retrieve", "invoke", "authorize_route_request"),
    ("agent/routes/codecompass_retrieve", "invoke", "resolve_request_capability"),
    (SERVICE, "invoke", "contains_client_authority"),
    (SERVICE, "invoke", "verify_retrieval_capability"),
]
TESTS = {
    "http": "test_codecompass_agentic_retrieval_adapters",
    "mcp": "test_codecompass_agentic_retrieval_adapters",
    "worker": "test_codecompass_agentic_retrieval_adapters",
    "orchestration": "test_codecompass_agentic_retrieval_service",
    "exact": "knowledge/test_knowledge_index_retrieval_service",
    "graph": "codecompass/test_codecompass_scoped_graph_search_service",
    "vector": "qdrant/test_qdrant_vector_store_unit",
    "fusion": "retrieval/test_retrieval_service",
    "sira": "sira/test_sira_retrieval_pipeline",
    "source_policy": "retrieval/test_retrieval_source_contract",
    "wiki": "wiki/test_wiki_hybrid_retrieval",
    "ranking": "test_universal_source_ranking",
    "authorization": "test_codecompass_agentic_retrieval_service",
}
TRACKS = [
    "active/todo.codecompass-sira-corpus-discriminative-retrieval",
    "active/todo.qdrant-vector-store-integration",
    "active/todo.agent-work-efficiency-semantic-redundancy",
    "active/todo.self-development-dual-path-exploration-codecompass",
    "archiv/todo.codecompass-universal-deterministic-source-ranking",
    "archiv/todo.codecompass-context-tool-provider",
    "archiv/todo.codecompass-retrieval-profile-source-policy",
    "active/todo.xerj-retrieval-reference-corpus-evaluation",
]


def locate(tree, kind, target):
    lines = []
    for node in ast.walk(tree):
        if kind == "literal" and isinstance(node, ast.Constant) and node.value == target:
            lines.append(node.lineno)
        elif kind in ("call", "invoke") and isinstance(node, ast.Call):
            if ast.unparse(node if kind == "call" else node.func) == target:
                lines.append(node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == target:
            if kind == "define":
                lines.append(node.lineno)
            if kind == "empty_default":
                body = node.body
                if (
                    len(body) == 1
                    and isinstance(body[0], ast.Return)
                    and isinstance(body[0].value, ast.List)
                    and not body[0].value.elts
                ):
                    lines.append(body[0].lineno)
    return sorted(lines)


def audit(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("unrecognized archive bytes")
        stream.seek(0)
        with ZipFile(stream) as archive:
            if archive.comment != REVISION.encode():
                raise ValueError("unexpected archive revision")
            files = {}
            for info in archive.infolist():
                _, _, key = info.filename.partition("/")
                if key in files:
                    raise ValueError("ambiguous member")
                files[key] = info

            def read(name):
                info = files[name]
                if info.file_size > 2_000_000:
                    raise ValueError("oversized member")
                return archive.read(info)

            checks = {}
            parsed = {}
            for label, probes in PROBES.items():
                checks[label] = []
                for module, kind, target in probes:
                    name = module + ".py"
                    if name not in parsed:
                        parsed[name] = ast.parse(read(name), filename=name)
                    lines = locate(parsed[name], kind, target)
                    if not lines:
                        raise ValueError(f"missing static evidence for {name} {target}")
                    checks[label].append(dict(path=name, kind=kind, target=target, lines=lines))
            source = parsed[A + "retrieval_source_contract.py"]
            types = next(
                n.value
                for n in source.body
                if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == "SOURCE_TYPES"
            )
            if not isinstance(types, ast.Tuple) or not all(
                isinstance(n, ast.Constant) and type(n.value) is str for n in types.elts
            ):
                raise ValueError("unexpected source type declaration")
            smoke = {}
            for group, stem in TESTS.items():
                target = "tests/" + stem + ".py"
                tree = ast.parse(read(target), filename=target)
                tests = sorted(
                    n.name
                    for n in ast.walk(tree)
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
                )
                if not tests:
                    raise ValueError(f"No test functions in {target}")
                smoke[group] = dict(path=target, tests_found=len(tests), executed=False)
            tracks = {}
            for stem in TRACKS:
                name = "todos/" + stem + ".json"
                obj = json.loads(read(name))
                tracks[name] = {"id": obj.get("id"), "declared_status": obj.get("status")}
            licenses = {
                name: hashlib.sha256(read(name)).hexdigest()
                for name in ["LICENSE", "LICENSE.en.md", "COMMERCIAL-LICENSE.en.md"]
            }
    return dict(
        schema="codecompass.ananta.static.v1",
        revision=REVISION,
        archive_sha256=ARCHIVE,
        runtime_tested=False,
        signature_verified=False,
        paths=checks,
        smoke_candidates=smoke,
        source_types=[n.value for n in types.elts],
        related_tracks=tracks,
        license_file_digests=licenses,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--path", choices=sorted(PROBES))
    args = parser.parse_args()
    result = audit(args.archive)
    if args.path:
        result["paths"] = {args.path: result["paths"][args.path]}
    print(json.dumps(result, indent=2, ensure_ascii=False))
