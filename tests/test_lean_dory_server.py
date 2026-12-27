import unittest
from unittest.mock import patch

from scripts.lean_role_server import command, main


def build(**kwargs):
    return command("server", "file.gguf", 18756, "/private", **kwargs)


def option(cmd, flag):
    return cmd[cmd.index(flag) + 1]


class DoryServerTests(unittest.TestCase):
    def test_existing_qwen_defaults(self):
        cmd = build()
        self.assertEqual(option(cmd, "-c"), "15360")
        self.assertEqual(option(cmd, "-ctk"), "q8_0")
        self.assertEqual(option(cmd, "-ctv"), "q8_0")
        for flag in ("--override-kv", "--alias", "-ngl", "--reasoning"):
            self.assertNotIn(flag, cmd)

    def test_isolated_dory(self):
        cmd = build(dory2=True)
        for flag, value in {
            "--host": "127.0.0.1",
            "--cache-ram": "0",
            "--slot-save-path": "/private",
            "-np": "5",
            "-ctk": "f16",
            "-ctv": "f16",
            "-ngl": "999",
            "--alias": "dory",
            "--reasoning": "off",
            "--override-kv": "dory2.num_loops=int:2,dory2.recurrent_kv_cache_mode=str:last_loop",
        }.items():
            self.assertEqual(option(cmd, flag), value)
        for flag in ("--no-kv-unified", "--slots", "--jinja", "--no-context-shift"):
            self.assertIn(flag, cmd)

    def test_cli_cpu_profile(self):
        args = [
            "lean_role_server.py",
            "--binary",
            "server",
            "--model",
            "file.gguf",
            "--port",
            "18756",
            "--dory2",
            "--cpu",
            "--loops",
            "4",
            "--alias",
            "alternate",
            "--ctx-per-slot",
            "2048",
            "--kv-mode",
            "per_loop",
        ]
        with patch("sys.argv", args), patch("scripts.lean_role_server.subprocess.call", return_value=7) as run:
            self.assertEqual(main(), 7)
        cmd = run.call_args.args[0]
        self.assertEqual(option(cmd, "-c"), "10240")
        self.assertEqual(option(cmd, "-ngl"), "0")
        self.assertEqual(option(cmd, "--alias"), "alternate")
        self.assertEqual(
            option(cmd, "--override-kv"), "dory2.num_loops=int:4,dory2.recurrent_kv_cache_mode=str:per_loop"
        )

    def test_bad_settings(self):
        for kwargs in (
            dict(loops=2),
            dict(kv_mode="last_loop"),
            dict(ctx_per_slot=0),
            dict(ctx_per_slot=2**31),
            dict(dory2=True, loops=0),
            dict(dory2=True, loops=5),
            dict(dory2=True, loops=True),
            dict(dory2=True, kv_mode="unknown"),
            dict(alias=""),
            dict(alias="first,second"),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                build(**kwargs)
