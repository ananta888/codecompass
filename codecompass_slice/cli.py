"""Command-line adapter for the CodeCompass vertical slice.

The CLI is a thin presentation layer: it parses arguments, delegates to the
slice services and emits deterministic JSON. Domain failures become bounded
error envelopes with exit code 1; usage failures stay with argparse (exit 2).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any, Sequence

from .indexer import RepositoryIndexer
from .query_service import VALID_NEIGHBORHOOD_DIRECTIONS, SliceQueryService


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="codecompass-slice", description="CodeCompass vertical slice CLI")
    subcommands = parser.add_subparsers(dest="command", required=True)

    from . import blood
    from .verify import add_arguments

    blood.add_arguments(subcommands.add_parser("blood", help="translate a pure Blood specification to Python"))
    add_arguments(subcommands.add_parser("verify", help="check a restricted integer function against a contract"))

    index_parser = subcommands.add_parser("index", help="build the graph index for a repository")
    _add_repository_arguments(index_parser)
    index_parser.add_argument("--full", action="store_true", help="ignore the analysis cache and refresh it")
    index_parser.add_argument("--strict", action="store_true", help="exit 1 for failed index quality checks")
    quality = subcommands.add_parser("quality", help="audit index integrity and optional retrieval regressions")
    _add_repository_arguments(quality)
    quality.add_argument("--cases", help="labeled JSON or TSV questions")
    quality.add_argument("--baseline", help="previous quality report or benchmark")
    quality.add_argument("--manifest", help="override default manifest path")
    quality.add_argument("--pretty", action="store_true")
    index_parser.add_argument("--pretty", action="store_true", help="pretty-print the JSON result")

    query_parser = subcommands.add_parser("query", help="rank repository files for a question")
    _add_repository_arguments(query_parser)
    query_parser.add_argument("--question", required=True, help="natural-language question")
    query_parser.add_argument("--limit", type=int, default=10, help="maximum number of results (1..50)")
    mode = query_parser.add_mutually_exclusive_group()
    query_parser.add_argument("--multistage", action="store_true", help="draft and review claims with local Qwen")
    mode.add_argument("--lean-recursive", action="store_true", help="require a Lean graph certificate before recursion")
    query_parser.add_argument(
        "--local-qwen", metavar="URL", help="opt in to a local llama.cpp model for recursive queries"
    )
    query_parser.add_argument(
        "--trust-lean-project", metavar="MODULE", help="audit a prebuilt module in the trusted parent of --repo"
    )
    mode.add_argument("--lean-chain", action="store_true", help="emit proof-chain chat messages and citations")
    mode.add_argument("--lean-prompt", action="store_true", help="emit Lean chat messages and citations")
    query_parser.add_argument("--pretty", action="store_true")

    mini = subcommands.add_parser("mini", help="run the integrated multistage Lean harness on local Qwen")
    _add_repository_arguments(mini)
    mini.add_argument("--question", required=True)
    mini.add_argument("--limit", type=int, default=5)
    mini.add_argument("--pretty", action="store_true")
    mini.add_argument("--ncm", choices=["native", "original", "auto"], help="legacy harness only (default: auto)")
    mini.add_argument("--roles", action="store_true", help="use five isolated slots on a dedicated local server")
    mini.add_argument("--role-config", metavar="FILE", help="JSON overrides per role (implies --roles)")
    mini.add_argument("--server", dest="local_qwen", default="http://127.0.0.1:18755")
    mini.add_argument("--trust-lean-project", metavar="MODULE")
    mini.set_defaults(lean_recursive=True, multistage=True)

    node_parser = subcommands.add_parser("node", help="show one graph node with its incident edges")
    _add_repository_arguments(node_parser)
    node_parser.add_argument("--node-id", required=True, help="graph node identifier")
    node_parser.add_argument("--pretty", action="store_true")

    neighborhood_parser = subcommands.add_parser("neighborhood", help="bounded BFS neighborhood around one node")
    _add_repository_arguments(neighborhood_parser)
    neighborhood_parser.add_argument("--node-id", required=True, help="graph node identifier")
    neighborhood_parser.add_argument(
        "--direction",
        default="both",
        choices=sorted(VALID_NEIGHBORHOOD_DIRECTIONS),
        help="traversal direction (default: both)",
    )
    neighborhood_parser.add_argument("--depth", type=int, default=2, help="traversal depth bound (1..10)")
    neighborhood_parser.add_argument("--max-nodes", type=int, default=50, help="node bound (1..500)")
    neighborhood_parser.add_argument("--edge-type", action="append", help="restrict traversal, repeat for more types")
    neighborhood_parser.add_argument("--pretty", action="store_true")

    architecture_parser = subcommands.add_parser("architecture", help="run a whitelisted architecture query")
    _add_repository_arguments(architecture_parser)
    architecture_parser.add_argument("--query-type", required=True, help="whitelisted kernel query type")
    architecture_parser.add_argument("--seed", required=True, help="seed name, node id or path fragment")
    architecture_parser.add_argument("--field", default=None, help="optional field name for field queries")
    architecture_parser.add_argument("--depth", type=int, default=None, help="traversal depth bound")
    architecture_parser.add_argument("--pretty", action="store_true")

    subcommands.add_parser("serve-mcp", help="serve the CodeCompass MCP tools over stdio")
    return parser


def _add_repository_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repo", required=True, help="repository root to index/query")
    parser.add_argument("--index", required=True, help="graph index JSON artifact path")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    pretty = bool(getattr(args, "pretty", False))
    try:
        payload = _dispatch(args)
    except (ValueError, OSError, RuntimeError) as exc:
        _emit({"error": type(exc).__name__, "message": str(exc)}, pretty=pretty)
        return 1
    if payload is None:
        return 0
    _emit(payload, pretty=pretty)
    if args.command == "blood":
        return int(payload.get("passed") is False or payload["python"] in {"counterexample", "no_returning_cases"})
    if args.command == "quality":
        return 0 if payload["passed"] else 1
    if (
        args.command in {"query", "mini"}
        and args.lean_recursive
        and not (payload.get("messages") or payload.get("content"))
    ):
        return 1
    if args.command == "index" and args.strict:
        return 0 if payload["summary"]["quality"]["passed"] else 1
    return 1 if args.command == "verify" and not args.draft and not payload["accepted"] else 0


def _dispatch(args: argparse.Namespace) -> dict[str, Any] | None:
    if args.command == "blood":
        from .blood import execute

        return execute(args)
    if args.command == "verify":
        from .verify import execute

        return execute(args)
    if args.command == "quality":
        from .quality import assess

        return assess(args.repo, args.index, cases=args.cases, baseline=args.baseline, manifest_path=args.manifest)
    if args.command == "index":
        result = RepositoryIndexer(repo_root=args.repo, index_path=args.index).index(incremental=not args.full)
        return result.as_payload()
    if args.command in {"query", "mini"}:
        roles = args.command == "mini" and (args.roles or args.role_config is not None)
        if roles and args.ncm is not None:
            raise ValueError("Configure ncm per role in --role-config instead of using --ncm")
        service = SliceQueryService(repo_root=args.repo, index_path=args.index)
        reply = service.query(args.question, limit=args.limit)
        if args.multistage and not args.local_qwen:
            raise ValueError("--multistage requires --local-qwen")
        if (args.local_qwen or args.trust_lean_project) and not args.lean_recursive:
            raise ValueError("Use --lean-recursive with model or project verification options")
        if args.lean_recursive:
            from .lean_recursive import recursive_prompt

            audit = None
            if args.trust_lean_project:
                from pathlib import Path

                from .lean_project_check import check_project

                graph = reply.get("lean_chain")
                if not graph or reply.get("stale_sources") or reply.get("ambiguous_symbols"):
                    raise ValueError("A fresh unambiguous Lean graph is required")
                names = [n["name"] for n in graph["nodes"] if n["number"] in graph["order"]]
                audit = check_project(Path(args.repo).resolve().parent, args.trust_lean_project, names, trusted=True)
                if audit["status"] != "accepted":
                    return dict(project_audit=audit, messages=[], warnings=["project_audit_failed"])
            if roles:
                from .lean_role_config import read_role_config
                from .lean_roles import run_roles

                result = run_roles(reply, args.local_qwen, config=read_role_config(args.role_config))
            elif args.local_qwen:
                from .lean_local import run_local

                ncm = (args.ncm or "auto") if args.command == "mini" else "native"
                result = run_local(reply, args.local_qwen, staged=args.multistage, ncm=ncm)
            else:
                result = recursive_prompt(reply)
            return dict(result, project_audit=audit)
        if args.lean_prompt or args.lean_chain:
            from .lean_context import prompt_bundle

            return prompt_bundle(reply, chain=args.lean_chain)
        return reply
    if args.command == "node":
        service = SliceQueryService(repo_root=args.repo, index_path=args.index)
        return service.node(args.node_id)
    if args.command == "neighborhood":
        service = SliceQueryService(repo_root=args.repo, index_path=args.index)
        return service.neighborhood(
            args.node_id,
            direction=args.direction,
            depth=args.depth,
            max_nodes=args.max_nodes,
            edge_types=args.edge_type,
        )
    if args.command == "architecture":
        service = SliceQueryService(repo_root=args.repo, index_path=args.index)
        return service.architecture(args.query_type, args.seed, field=args.field, depth=args.depth)
    if args.command == "serve-mcp":
        from codecompass_mcp.server import serve_stdio

        serve_stdio()
        return None
    raise ValueError(f"codecompass_slice_unknown_command:{args.command}")


def _emit(payload: dict[str, Any], *, pretty: bool) -> None:
    print(
        json.dumps(
            payload,
            indent=2 if pretty else None,
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )
    )
    sys.stdout.flush()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
