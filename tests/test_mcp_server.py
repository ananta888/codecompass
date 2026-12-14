"""MCP stdio server protocol tests (stdlib-only, fully headless)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from tests.support import FIXTURE_REPO, FIXTURE_SYMBOL_COUNT

from codecompass_mcp.server import (
    PARSE_ERROR,
    PROTOCOL_VERSION,
    TOOL_NAMES,
    CodeCompassMcpServer,
    serve_stdio,
)


def _decode(response_text: str) -> dict:
    rows = [line for line in response_text.splitlines() if line.strip()]
    return json.loads(rows[0]) if rows else {}


class McpHandshakeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = CodeCompassMcpServer()

    def test_initialize_handshake(self) -> None:
        response = self.server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        result = response["result"]
        self.assertEqual(result["protocolVersion"], PROTOCOL_VERSION)
        self.assertEqual(result["serverInfo"]["name"], "codecompass-mcp")
        self.assertIn("tools", result["capabilities"])

    def test_notification_gets_no_response(self) -> None:
        self.assertIsNone(
            self.server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"})
        )

    def test_ping_and_tools_list(self) -> None:
        self.assertEqual(self.server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"], {})
        tools = self.server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([tool["name"] for tool in tools], list(TOOL_NAMES))
        for tool in tools:
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_protocol_errors_are_bounded(self) -> None:
        unknown = self.server.handle_message({"jsonrpc": "2.0", "id": 4, "method": "does/not/exist"})
        self.assertEqual(unknown["error"]["code"], -32601)
        bad_version = self.server.handle_message({"jsonrpc": "1.0", "id": 5, "method": "ping"})
        self.assertEqual(bad_version["error"]["code"], -32600)
        not_object = self.server.handle_message(["ping"])
        self.assertEqual(not_object["error"]["code"], -32600)


class McpToolCallTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = CodeCompassMcpServer()
        self._tmp = tempfile.TemporaryDirectory(prefix="codecompass-mcp-test-")
        self.index_path = str(Path(self._tmp.name) / "index.json")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _call(self, name: str, arguments: dict) -> dict:
        response = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        return response["result"]

    def test_health_reports_server_state(self) -> None:
        result = self._call("codecompass.health", {})
        payload = json.loads(result["content"][0]["text"])
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["tools"], list(TOOL_NAMES))

    def test_health_detects_missing_index(self) -> None:
        result = self._call("codecompass.health", {"index_path": self.index_path})
        payload = json.loads(result["content"][0]["text"])
        self.assertEqual(payload["status"], "index_missing")
        self.assertFalse(payload["index_exists"])

    def test_index_then_query_round_trip(self) -> None:
        index_result = self._call(
            "codecompass.index",
            {"repo_path": str(FIXTURE_REPO), "index_path": self.index_path},
        )
        self.assertFalse(index_result["isError"])
        summary = json.loads(index_result["content"][0]["text"])
        self.assertEqual(summary["summary"]["symbol_count"], FIXTURE_SYMBOL_COUNT)

        query_result = self._call(
            "codecompass.query",
            {
                "repo_path": str(FIXTURE_REPO),
                "index_path": self.index_path,
                "question": "slugify normalize",
            },
        )
        envelope = json.loads(query_result["content"][0]["text"])
        self.assertEqual(envelope["schema"], "codecompass.slice.query_result.v1")
        self.assertTrue(envelope["results"])

    def test_query_without_index_fails_closed(self) -> None:
        result = self._call(
            "codecompass.query",
            {"repo_path": str(FIXTURE_REPO), "index_path": self.index_path, "question": "x"},
        )
        self.assertTrue(result["isError"])
        self.assertIn("index_not_found", result["content"][0]["text"])

    def test_missing_arguments_are_reported(self) -> None:
        result = self._call("codecompass.query", {"repo_path": str(FIXTURE_REPO)})
        self.assertTrue(result["isError"])
        self.assertIn("missing_argument", result["content"][0]["text"])

    def test_unknown_tool_is_rejected(self) -> None:
        response = self.server.handle_message(
            {
                "jsonrpc": "2.0",
                "id": 8,
                "method": "tools/call",
                "params": {"name": "codecompass.drop_table", "arguments": {}},
            }
        )
        self.assertEqual(response["error"]["code"], -32601)


class ServeStdioTest(unittest.TestCase):
    def test_line_protocol_round_trip(self) -> None:
        stdin = io.StringIO(
            "\n".join(
                [
                    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                    json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                    "{not json",
                    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
                    "",
                ]
            )
            + "\n"
        )
        stdout = io.StringIO()
        exit_code = serve_stdio(input_stream=stdin, output_stream=stdout)
        self.assertEqual(exit_code, 0)
        responses = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["result"]["protocolVersion"], PROTOCOL_VERSION)
        self.assertEqual(responses[1]["error"]["code"], PARSE_ERROR)
        self.assertEqual(responses[2]["result"], {})


if __name__ == "__main__":
    unittest.main()
