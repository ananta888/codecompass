"""stdio MCP server exposing the CodeCompass vertical-slice tools.

The server speaks MCP over stdio using JSON-RPC 2.0 (protocol version
``2024-11-05``). It is a pure adapter layer: argument validation, bounded
error envelopes and transport. Domain work is delegated to
``codecompass_slice`` services, which stay independent of any MCP concern
(dependency inversion: the transport depends on the slice, never vice versa).

Least privilege note: the tools read and index local filesystem paths that the
operator supplies. Run the server only where that access is intended.
"""

from __future__ import annotations

import json
import platform
import sys
from pathlib import Path
from typing import Any, TextIO

from codecompass_slice import __version__ as SLICE_VERSION
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.query_service import SliceQueryService

PROTOCOL_VERSION = "2024-11-05"
JSON_RPC_VERSION = "2.0"
SERVER_INFO = {"name": "codecompass-mcp", "version": SLICE_VERSION}

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INTERNAL_ERROR = -32603

TOOL_NAMES = (
    "codecompass.health",
    "codecompass.index",
    "codecompass.quality",
    "codecompass.neighborhood",
    "codecompass.query",
    "codecompass.node",
    "codecompass.architecture",
    "codecompass.blood",
)

_TOOL_SCHEMAS: tuple[dict[str, Any], ...] = (
    {
        "name": "codecompass.health",
        "description": "Report server status; optionally verify that an index artifact exists.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "index_path": {"type": "string", "description": "Optional graph index artifact to check."},
            },
            "required": [],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.index",
        "description": "Build the CodeCompass graph index for a repository (deterministic manifest hash).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Repository root to index."},
                "index_path": {"type": "string", "description": "Graph index JSON artifact path."},
                "incremental": {"type": "boolean", "default": True},
                "manifest_path": {
                    "type": "string",
                    "description": "Optional manifest JSON path (default: <index>.manifest.json).",
                },
            },
            "required": ["repo_path", "index_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.quality",
        "description": "Verify graph, file digests, and optional retrieval quality against a baseline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                key: {"type": "string"} for key in ("repo_path", "index_path", "manifest_path", "cases", "baseline")
            },
            "required": ["repo_path", "index_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.neighborhood",
        "description": "Trace incoming or outgoing relations, including HTTP and declared cross-language contracts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "index_path": {"type": "string"},
                "node_id": {"type": "string"},
                "direction": {"enum": ["incoming", "outgoing", "both"]},
                "depth": {"type": "integer", "minimum": 1, "maximum": 10},
                "max_nodes": {"type": "integer", "minimum": 1, "maximum": 500},
                "edge_types": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["repo_path", "index_path", "node_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.query",
        "description": "Rank repository files for a question and return bounded evidence snippets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Repository root the index was built from."},
                "index_path": {"type": "string", "description": "Graph index JSON artifact path."},
                "question": {"type": "string", "description": "Natural-language question."},
                "ncm": {"type": "string", "enum": ["auto", "original", "native"]},
                "lean_roles": {
                    "type": "boolean",
                    "description": "Use isolated roles on a dedicated host-configured Qwen server.",
                },
                "lean_mini": {
                    "type": "boolean",
                    "description": "Run the multistage Qwen harness if configured by the host.",
                },
                "lean_recursive": {
                    "type": "boolean",
                    "description": "Prepare a hierarchical prompt after verifying the dependency graph with Lean.",
                },
                "lean_chain": {"type": "boolean", "description": "Use the static Lean chain for chat messages."},
                "lean_prompt": {"type": "boolean", "description": "Emit Lean chat messages and citations."},
                "limit": {"type": "integer", "description": "Maximum results (1..50, default 10)."},
            },
            "required": ["repo_path", "index_path", "question"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.node",
        "description": "Return one graph node with its bounded incident edges.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Repository root the index was built from."},
                "index_path": {"type": "string", "description": "Graph index JSON artifact path."},
                "node_id": {"type": "string", "description": "Graph node identifier (e.g. py:<file>::<Symbol>)."},
            },
            "required": ["repo_path", "index_path", "node_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.architecture",
        "description": "Run a whitelisted kernel architecture query (e.g. dto-impact) with evidence paths.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Repository root the index was built from."},
                "index_path": {"type": "string", "description": "Graph index JSON artifact path."},
                "query_type": {
                    "type": "string",
                    "description": "Whitelisted query type (see error payload for valid types).",
                },
                "seed": {"type": "string", "description": "Seed name, node id or path fragment."},
                "field": {"type": "string", "description": "Optional field name for field queries."},
                "depth": {"type": "integer", "description": "Optional traversal depth bound."},
            },
            "required": ["repo_path", "index_path", "query_type", "seed"],
            "additionalProperties": False,
        },
    },
    {
        "name": "codecompass.blood",
        "description": "Check a selected Blood query hit and test generated Python on a finite i64 grid. "
        "Requires operator opt-in. Optional native parity gives no general proof.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Relative path from a query result."},
                "source_sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                "domain": {"type": "string", "description": "Inclusive, e.g. 0..15. At most 256 tuples."},
                "native": {"type": "boolean", "default": False},
            },
            "required": ["source", "source_sha256", "domain"],
            "additionalProperties": False,
        },
    },
)


class CodeCompassMcpServer:
    """Stateless MCP message dispatcher (one instance may serve many sessions)."""

    def handle_message(self, message: Any) -> dict[str, Any] | None:
        """Handle one decoded JSON-RPC message; return ``None`` for notifications."""
        if not isinstance(message, dict):
            return _error_response(None, INVALID_REQUEST, "invalid_request: message must be an object")
        if message.get("jsonrpc") != JSON_RPC_VERSION:
            return _error_response(message.get("id"), INVALID_REQUEST, "invalid_request: jsonrpc must be '2.0'")
        method = message.get("method")
        if not isinstance(method, str) or not method:
            return _error_response(message.get("id"), INVALID_REQUEST, "invalid_request: method must be a string")
        request_id = message.get("id")

        if method == "initialize":
            return _result_response(
                request_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": SERVER_INFO,
                },
            )
        if method == "notifications/initialized" or method.startswith("notifications/"):
            return None
        if method == "ping":
            return _result_response(request_id, {})
        if method == "tools/list":
            return _result_response(request_id, {"tools": list(_TOOL_SCHEMAS)})
        if method == "tools/call":
            return self._handle_tool_call(request_id, message.get("params"))
        return _error_response(request_id, METHOD_NOT_FOUND, f"method_not_found:{method}")

    def _handle_tool_call(self, request_id: Any, params: Any) -> dict[str, Any]:
        arguments = (params or {}).get("arguments") if isinstance(params, dict) else None
        tool_name = params.get("name") if isinstance(params, dict) else None
        if not isinstance(tool_name, str) or tool_name not in TOOL_NAMES:
            return _error_response(request_id, METHOD_NOT_FOUND, f"unknown_tool:{tool_name}")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _error_response(request_id, INVALID_REQUEST, "invalid_request: arguments must be an object")
        try:
            payload = _dispatch_tool(tool_name, arguments)
        except (ValueError, OSError, RuntimeError) as exc:
            return _result_response(request_id, _tool_error_result(str(exc)))
        result = _tool_result(payload)
        if tool_name == "codecompass.blood" and not payload["passed"]:
            result["isError"] = True
        return _result_response(request_id, result)


def _dispatch_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if tool_name == "codecompass.health":
        return _tool_health(arguments)
    if tool_name == "codecompass.blood":
        return _tool_blood(arguments)
    if tool_name == "codecompass.index":
        return _tool_index(arguments)
    if tool_name == "codecompass.quality":
        from codecompass_slice.quality import assess

        return assess(
            _required_str(arguments, "repo_path"),
            _required_str(arguments, "index_path"),
            manifest_path=_optional_str(arguments, "manifest_path"),
            cases=_optional_str(arguments, "cases"),
            baseline=_optional_str(arguments, "baseline"),
        )
    if tool_name == "codecompass.neighborhood":
        filters = arguments.get("edge_types")
        if filters is not None and (not isinstance(filters, list) or not all(isinstance(t, str) for t in filters)):
            raise ValueError("invalid_edge_types")
        if any(type(arguments.get(key, 1)) is not int for key in ("depth", "max_nodes")):
            raise ValueError("invalid_traversal_limits")
        return _build_service(arguments).neighborhood(
            _required_str(arguments, "node_id"),
            direction=arguments.get("direction", "both"),
            depth=arguments.get("depth", 2),
            max_nodes=arguments.get("max_nodes", 50),
            edge_types=filters,
        )
    if tool_name == "codecompass.query":
        return _tool_query(arguments)
    if tool_name == "codecompass.node":
        return _tool_node(arguments)
    if tool_name == "codecompass.architecture":
        return _tool_architecture(arguments)
    raise ValueError(f"unknown_tool:{tool_name}")


def _tool_blood(arguments: dict[str, Any]) -> dict[str, Any]:
    import os
    import secrets

    from codecompass_slice.blood import run_domain

    native = arguments.get("native", False)
    if type(native) is not bool or arguments.keys() - {"source", "source_sha256", "domain", "native"}:
        raise ValueError("invalid Blood options")

    def configured(name: str) -> Path:
        path = Path(os.environ.get("CODECOMPASS_BLOOD_" + name, ""))
        if not path.is_absolute() or path.resolve() != path or not path.is_dir():
            raise ValueError(f"Host must configure an absolute CODECOMPASS_BLOOD_{name} directory")
        return path

    repo, output = configured("ROOT"), configured("OUT")
    tools = configured("TOOLS") if native else None
    if tools and (tools.is_relative_to(repo) or repo.is_relative_to(tools)):
        raise ValueError("native tools must be separate from the repository")
    return run_domain(
        repo,
        _required_str(arguments, "source"),
        output / secrets.token_hex(16),
        _required_str(arguments, "domain"),
        source_sha256=_required_str(arguments, "source_sha256"),
        native_tools=tools,
    )


def _tool_health(arguments: dict[str, Any]) -> dict[str, Any]:
    index_path = _optional_str(arguments, "index_path")
    payload: dict[str, Any] = {
        "status": "ok",
        "server": SERVER_INFO,
        "slice_version": SLICE_VERSION,
        "python": platform.python_version(),
        "tools": list(TOOL_NAMES),
    }
    if index_path is not None:
        payload["index_exists"] = Path(index_path).is_file()
        if not payload["index_exists"]:
            payload["status"] = "index_missing"
    return payload


def _tool_index(arguments: dict[str, Any]) -> dict[str, Any]:
    repo_path = _required_str(arguments, "repo_path")
    index_path = _required_str(arguments, "index_path")
    manifest_path = _optional_str(arguments, "manifest_path")
    incremental = arguments.get("incremental", True)
    if not isinstance(incremental, bool):
        raise ValueError("invalid_incremental")
    result = RepositoryIndexer(
        repo_root=repo_path,
        index_path=index_path,
        manifest_path=manifest_path,
    ).index(incremental=incremental)
    return result.as_payload()


def _tool_query(arguments: dict[str, Any]) -> dict[str, Any]:
    service = _build_service(arguments)
    question = _required_str(arguments, "question")
    limit = arguments.get("limit")
    roles = arguments.get("lean_roles", False)
    if not isinstance(roles, bool):
        raise ValueError("invalid_lean_roles")
    if roles and arguments.keys() - {"repo_path", "index_path", "question", "limit", "lean_roles"}:
        raise ValueError("lean_roles accepts only repo_path, index_path, question and limit")
    default_limit = 5 if roles or arguments.get("lean_mini") is True else 10
    reply = service.query(question, limit=int(limit) if isinstance(limit, int) else default_limit)
    if roles:
        import os

        from codecompass_slice.lean_role_config import read_role_config
        from codecompass_slice.lean_roles import run_roles

        server = os.environ.get("CODECOMPASS_ROLE_SERVER")
        if not server:
            raise ValueError("Host must configure CODECOMPASS_ROLE_SERVER for isolated roles")
        return run_roles(reply, server, config=read_role_config(os.environ.get("CODECOMPASS_ROLE_CONFIG")))
    if arguments.get("lean_mini") is True:
        import os

        from codecompass_slice.lean_local import run_local

        server = os.environ.get("CODECOMPASS_MINI_SERVER")
        if not server:
            raise ValueError("Host must configure CODECOMPASS_MINI_SERVER to enable local Qwen")
        return run_local(reply, server, staged=True, ncm=arguments.get("ncm", "auto"))
    if arguments.get("lean_recursive") is True:
        from codecompass_slice.lean_recursive import recursive_prompt

        return recursive_prompt(reply)
    chain = arguments.get("lean_chain") is True
    if chain or arguments.get("lean_prompt") is True:
        from codecompass_slice.lean_context import prompt_bundle

        return prompt_bundle(reply, chain=chain)
    return reply


def _tool_node(arguments: dict[str, Any]) -> dict[str, Any]:
    service = _build_service(arguments)
    return service.node(_required_str(arguments, "node_id"))


def _tool_architecture(arguments: dict[str, Any]) -> dict[str, Any]:
    service = _build_service(arguments)
    depth = arguments.get("depth")
    return service.architecture(
        _required_str(arguments, "query_type"),
        _required_str(arguments, "seed"),
        field=_optional_str(arguments, "field"),
        depth=int(depth) if isinstance(depth, int) else None,
    )


def _build_service(arguments: dict[str, Any]) -> SliceQueryService:
    repo_path = _required_str(arguments, "repo_path")
    index_path = _required_str(arguments, "index_path")
    if not Path(index_path).is_file():
        raise ValueError(f"codecompass_mcp_index_not_found:{index_path}")
    return SliceQueryService(repo_root=repo_path, index_path=index_path)


def _required_str(arguments: dict[str, Any], name: str) -> str:
    value = arguments.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing_argument:{name}")
    return value.strip()


def _optional_str(arguments: dict[str, Any], name: str) -> str | None:
    value = arguments.get(name)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"invalid_argument:{name}")
    return value.strip()


def _tool_result(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)}],
        "isError": False,
    }


def _tool_error_result(message: str) -> dict[str, Any]:
    return {
        "content": [
            {"type": "text", "text": json.dumps({"error": "tool_error", "message": message}, ensure_ascii=False)}
        ],
        "isError": True,
    }


def _result_response(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": JSON_RPC_VERSION, "id": request_id, "result": result}


def _error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": JSON_RPC_VERSION, "id": request_id, "error": {"code": code, "message": message}}


def serve_stdio(input_stream: TextIO | None = None, output_stream: TextIO | None = None) -> int:
    """Run the stdio loop: one JSON-RPC message per line, one response per line."""
    stdin = input_stream if input_stream is not None else sys.stdin
    stdout = output_stream if output_stream is not None else sys.stdout
    server = CodeCompassMcpServer()
    while True:
        try:
            line = stdin.readline()
        except KeyboardInterrupt:  # pragma: no cover
            break
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            response = _error_response(None, PARSE_ERROR, "parse_error: invalid JSON")
        else:
            response = server.handle_message(message)
        if response is None:
            continue
        try:
            stdout.write(json.dumps(response, ensure_ascii=False, sort_keys=True, default=str) + "\n")
            stdout.flush()
        except (BrokenPipeError, ValueError):  # pragma: no cover - client went away
            break
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(serve_stdio())
