import unittest
from unittest.mock import Mock, patch

from codecompass_slice.lean_slots import IsolatedSlots
from scripts.lean_dory_benchmark import PairedCalls, pair, routes, staged_question

Q = "http://127.0.0.1:18755"
D = "http://127.0.0.1:18756"


class DoryIntegration(unittest.TestCase):
    def test_explicit_chat_template(self):
        messages = [dict(role="system", content="System"), dict(role="user", content="Question")]
        expected = (
            "<|im_start|>system\nSystem<|im_end|>\n<|im_start|>user\nQuestion<|im_end|>\n"
            "<|im_start|>assistant\n<think></think>"
        )

        def serve(port, path, body=None):
            if path == "/slots":
                return [{"id": i} for i in range(5)]
            if path == "/props":
                return dict(model_alias="dory" if port == 18756 else "qwen")
            if path == "/lora-adapters":
                return []
            self.assertEqual(port, 18756)
            if path == "/apply-template":
                self.assertFalse(body["chat_template_kwargs"]["enable_thinking"])
                return dict(prompt=rendered)
            if path == "/completion":
                self.assertEqual(body["prompt"], expected)
                self.assertEqual(body["top_k"], 0)
                self.assertEqual(body["id_slot"], 1)
                return dict(
                    id_slot=1,
                    model="dory",
                    content="test",
                    tokens_evaluated=8,
                    tokens_predicted=1,
                    timings=dict(cache_n=0),
                    truncated=False,
                    stop_type="eos",
                    generation_settings=dict(lora=[], temperature=0),
                )
            return dict(id_slot=1, n_erased=10)

        with (
            patch("codecompass_slice.lean_slots._http", side_effect=serve),
            IsolatedSlots(Q, routes=routes(Q, D, "fallback")) as client,
        ):
            rendered = expected
            self.assertEqual(client.request("creator", messages, turn=1)["model"], "dory")
            for rendered in ("", "<think>", expected.replace("System", "wrong")):
                with self.assertRaises(RuntimeError):
                    client.request("creator", messages, turn=2)

    def test_shared_prefix_is_bound_to_inputs(self):
        client = Mock()
        client.request.return_value = dict(model="qwen", content="unchanged")
        history = []
        PairedCalls(client, "fallback", history).request("planner", [], ["1"], turn=0)
        for args in (("critic", [], ["1"]), ("planner", [], ["2"]), ("planner", ["other"], ["1"])):
            with self.assertRaises(RuntimeError):
                PairedCalls(client, "alternate", history).request(*args, turn=0)
        with self.assertRaises(RuntimeError):
            PairedCalls(client, "fallback", []).request("creator", [], None, turn=1)
        with self.assertRaises(ValueError):
            routes(Q, Q, "alternate")

    def test_equal_input_until_actual_split(self):
        row = {k: k for k in ("i", "key", "q", "ids", "manifest", "revision", "reply")}
        for depth in (1, 2):

            def pipeline(reply, settings, client, plans):
                calls = [client.request("creator", [], None, turn=i) for i in range(depth + 1)]
                return dict(calls=calls)

            clients = {k: Mock() for k in ("alternate", "fallback")}
            clients["fallback"].request.side_effect = [dict(model=m) for m in ("qwen", "dory", "dory")]
            clients["alternate"].request.return_value = dict(model="qwen")
            with patch("scripts.lean_dory_benchmark._pipeline", side_effect=pipeline):
                result = pair(row, {}, clients)
            self.assertEqual(result["diverged"], depth == 2)
            self.assertEqual(result["alternate"]["calls"][:2], result["fallback"]["calls"][:2])
            self.assertEqual(clients["alternate"].request.call_count, depth - 1)
            if depth == 2:
                self.assertEqual(result["fallback"]["calls"][-1]["model"], "dory")
                self.assertEqual(result["alternate"]["calls"][-1]["model"], "qwen")

    def test_staged_trials_match_live_calls(self):
        row = {k: k for k in ("i", "key", "q", "ids", "manifest", "revision", "reply")}

        def pipeline(reply, settings, client, plans):
            return dict(calls=[client.request("creator", [], None, turn=i) for i in range(3)])

        qwen = Mock()
        qwen.request.return_value = dict(model="qwen")
        dory = Mock()
        dory.request.side_effect = lambda *a, **kw: dict(model="dory")
        with patch("scripts.lean_dory_benchmark._pipeline", side_effect=pipeline):
            a = staged_question("initial", row, qwen, plan={})
            b = staged_question("fallback", row, dory, a)
            c = staged_question("alternate", row, qwen, b)
            self.assertEqual([x["model"] for x in c["alternate"]["calls"]], ["qwen", "dory", "qwen"])
            self.assertEqual([x["model"] for x in c["fallback"]["calls"]], ["qwen", "dory", "dory"])
            self.assertEqual(c["alternate"]["calls"][:2], c["fallback"]["calls"][:2])
            self.assertEqual(dory.request.call_count, 2)
            self.assertEqual(qwen.request.call_count, 2)
            with self.assertRaises(ValueError):
                staged_question("fallback", dict(row, reply="other"), dory, a)
            a["common"] = []
            with self.assertRaises(RuntimeError):
                staged_question("fallback", row, dory, a)
