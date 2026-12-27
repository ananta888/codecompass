"""CLI and MCP opt-in tests, without a model server."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_mcp.server import _TOOL_SCHEMAS, _tool_query
from codecompass_slice.cli import _dispatch, build_parser
from codecompass_slice.indexer import RepositoryIndexer
from codecompass_slice.lean_role_config import read_role_config
from codecompass_slice.query_service import SliceQueryService


class RoleInterfaceTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "src"
        root.mkdir()
        (root / "Example.lean").write_text("lemma tinyExample : True := by trivial\n")
        index = root.parent / "index.json"
        RepositoryIndexer(repo_root=root, index_path=index).index()
        self.cli = ["mini", "--repo", str(root), "--index", str(index), "--question", "tinyExample"]
        self.mcp = dict(repo_path=str(root), index_path=str(index), question="tinyExample", lean_roles=True)
        self.reply = SliceQueryService(repo_root=root, index_path=index).query("tinyExample", limit=5)
        self.config = {"creator": {"temperature": 0.3, "ncm": "native", "rlm": "off"}}
        self.file = root.parent / "roles.json"
        self.file.write_text(json.dumps(self.config))
        self.server = "http://127.0.0.1:18758"

    def test_cli_default_and_custom_roles(self):
        with patch("codecompass_slice.lean_roles.run_roles", return_value={"content": "ok"}) as run:
            parser = build_parser()
            result = _dispatch(parser.parse_args([*self.cli, "--roles"]))
            self.assertEqual(result["content"], "ok")
            run.assert_called_once_with(self.reply, "http://127.0.0.1:18755", config=None)
            _dispatch(parser.parse_args([*self.cli, "--role-config", str(self.file), "--server", self.server]))
            run.assert_called_with(self.reply, self.server, config=self.config)
            with self.assertRaisesRegex(ValueError, "per role"):
                _dispatch(parser.parse_args([*self.cli, "--ncm", "native", "--roles"]))
            self.assertEqual(run.call_count, 2)

    def test_host_only_mcp_configuration(self):
        query = next(t for t in _TOOL_SCHEMAS if t["name"] == "codecompass.query")
        self.assertEqual(query["inputSchema"]["properties"]["lean_roles"]["type"], "boolean")
        with (
            patch("codecompass_slice.lean_roles.run_roles", return_value={"content": "ok"}) as run,
            patch.dict("os.environ", {"CODECOMPASS_MINI_SERVER": self.server}, clear=True),
        ):
            with self.assertRaisesRegex(ValueError, "CODECOMPASS_ROLE_SERVER"):
                _tool_query(self.mcp)
            env = dict(CODECOMPASS_ROLE_SERVER=self.server, CODECOMPASS_ROLE_CONFIG=str(self.file))
            with patch.dict("os.environ", env):
                for key in ("role_config", "ncm", "server", "lean_mini"):
                    with self.subTest(key=key), self.assertRaisesRegex(ValueError, "lean_roles"):
                        _tool_query({**self.mcp, key: "unexpected"})
                with self.assertRaisesRegex(ValueError, "invalid_lean_roles"):
                    _tool_query({**self.mcp, "lean_roles": 1})
                self.assertEqual(_tool_query(self.mcp)["content"], "ok")
            run.assert_called_once_with(self.reply, self.server, config=self.config)

    def test_role_config_rejects_malformed_or_ambiguous_json(self):
        for data in ("[]", "null", "{", " " * 16384 + "{}", '{"critic":{"budget":1,"budget":2}}'):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                self.file.write_text(data)
                read_role_config(self.file)
