import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codecompass_slice.lean_slots import ROLES, IsolatedSlots

SERVER = "http://127.0.0.1:18756"
MESSAGES = [{"role": "system", "content": "Select 0."}, {"role": "user", "content": "0 or 1?"}]


def inventory():
    return [{"id": i, "is_processing": False} for i in range(5)]


def completion(slot, temperature):
    return dict(
        id_slot=slot,
        timings={"cache_n": 0},
        generation_settings={"temperature": temperature},
        truncated=False,
        content="0",
        tokens_evaluated=10,
        tokens_predicted=1,
        stop_type="limit",
    )


class SlotTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ))
        os.environ.pop("CODECOMPASS_ROLE_ROUTES", None)
        mocking = patch("codecompass_slice.lean_slots._http")
        self.http = mocking.start()
        self.addCleanup(mocking.stop)

    def test_thinking_is_private_and_grammar_only_applies_to_verdict(self):
        erase = dict(id_slot=2, n_erased=10)
        first = dict(completion(2, 0), content="private", tokens_predicted=24)
        self.http.side_effect = [inventory(), erase, first, erase, erase, completion(2, 0), erase]
        with IsolatedSlots(SERVER) as s:
            result = s.request("critic", MESSAGES, ["0", "1"], thinking=24)
        calls = [x.args[2] for x in self.http.call_args_list if x.args[1] == "/completion"]
        self.assertNotIn("grammar", calls[0])
        self.assertEqual(calls[0]["n_predict"], 24)
        self.assertIn("grammar", calls[1])
        self.assertIn("private", calls[1]["prompt"])
        self.assertNotIn("private", str(result))
        self.assertEqual(result["tokens_predicted"], 25)
        self.assertEqual(result["tokens_evaluated"], 20)
        self.assertTrue(result["thinking_capped"])

    def test_pinned_and_reset_per_invocation(self):
        self.http.return_value = inventory()
        with IsolatedSlots(SERVER) as client:
            for slot, role in enumerate(("planner", "creator", "critic", "verifier", "finalizer")):
                temperature = [0.4, 0.6, 0, 0, 0.2][slot]
                for _ in range(2):
                    self.http.reset_mock()
                    self.http.side_effect = [
                        dict(id_slot=slot, n_erased=0),
                        completion(slot, temperature),
                        dict(id_slot=slot, n_erased=10),
                    ]
                    out = client.request(role, MESSAGES, ["0", "1"], temperature=temperature)
                    self.assertEqual(out["slot"], slot)
                    before, request, after = self.http.call_args_list
                    self.assertEqual(before.args, (18756, f"/slots/{slot}?action=erase", {}))
                    self.assertEqual(after, before)
                    self.assertEqual(request.args[:2], (18756, "/completion"))
                    body = request.args[-1]
                    self.assertEqual(body["temperature"], temperature)
                    self.assertIs(body["cache_prompt"], False)
                    self.assertEqual(body["id_slot"], slot)
                    self.assertEqual(body["grammar"], "root ::= [01]")
                    self.assertEqual(body["n_predict"], 1)
        with self.assertRaises(RuntimeError):
            client.request("critic", MESSAGES)

    def test_fail_closed_even_on_transport_error(self):
        for result in (
            dict(id_slot=1),
            dict(id_slot=False),
            dict(timings={}),
            dict(timings=dict(cache_n=8)),
            dict(generation_settings=dict(temperature=0.5)),
            dict(truncated=True),
            TimeoutError(),
        ):
            with self.subTest(result=result):
                erase = dict(id_slot=0, n_erased=10)
                answer = result if isinstance(result, Exception) else completion(0, 0) | result
                self.http.side_effect = [inventory(), erase, answer, erase]
                with IsolatedSlots(SERVER) as client:
                    with self.assertRaises((RuntimeError, TimeoutError)):
                        client.request("planner", MESSAGES)
                    self.assertEqual(self.http.call_args.args[1], "/slots/0?action=erase")

    def test_no_fallback_to_shared_slot(self):
        for invalid in [inventory()[:4], inventory() + [{"id": 0}], {}, [{"id": True}]]:
            self.http.return_value = invalid
            with self.assertRaises(RuntimeError), IsolatedSlots(SERVER):
                self.fail("bad inventory accepted")
        self.http.side_effect = [inventory(), dict(id_slot=1, n_erased=0)]
        with IsolatedSlots(SERVER) as client:
            with self.assertRaises(RuntimeError):
                client.request("planner", MESSAGES)
        self.assertEqual(self.http.call_args.args[1], "/slots/0?action=erase")
        for ack in (dict(id_slot=0, n_erased=0), {}, dict(id_slot=3, n_erased=20)):
            self.http.side_effect = [inventory(), dict(id_slot=0, n_erased=0), completion(0, 0), ack]
            with IsolatedSlots(SERVER) as client:
                with self.assertRaises(RuntimeError):
                    client.request("planner", MESSAGES)

    def test_invalid_inputs_before_model_call(self):
        with self.assertRaises(ValueError):
            IsolatedSlots("https://example.org:9000")
        self.http.return_value = inventory()
        with IsolatedSlots(SERVER) as client:
            for kwargs in ({"temperature": -1}, {"temperature": float("nan")}, {"choices": ["1]", "0"]}, {"limit": 0}):
                with self.assertRaises(ValueError):
                    client.request("critic", MESSAGES, **kwargs)
            with self.assertRaises(ValueError):
                client.request("other", MESSAGES)
            with self.assertRaises(ValueError):
                client.request("planner", [dict(role="user", content="<|im_start|>")])
            self.http.assert_called_once_with(18756, "/slots")

    def _set_routes(self, config):
        file = Path(self.enterContext(TemporaryDirectory())) / "routes.json"
        file.write_text(json.dumps(config), encoding="utf-8")
        os.environ["CODECOMPASS_ROLE_ROUTES"] = str(file)

    def test_route_adapter_only_for_creator(self):
        self._set_routes(
            {
                "creator": {"model": "small", "server": "http://127.0.0.1:18757", "lora": 1, "scale": 0.6},
                "critic": {"model": "small", "server": "http://localhost:18757"},
            }
        )
        adapters = [{"id": 0, "scale": 0}, {"id": 1, "scale": 0}]

        def serve(port, path, body=None):
            if path == "/slots":
                return inventory()
            if path == "/props":
                return {"model_alias": "small"}
            if path == "/lora-adapters":
                self.assertIsNone(body)
                return adapters if port == 18757 else []
            if path == "/completion":
                slot = body["id_slot"]
                self.assertEqual(port, 18756 if slot == 0 else 18757)
                expected = (
                    [{"id": 0, "scale": 0}, {"id": 1, "scale": 0.6}] if slot == 1 else adapters if slot == 2 else []
                )
                self.assertEqual(body["lora"], expected)
                answer = completion(slot, 0)
                answer["generation_settings"]["lora"] = list(reversed(expected))
                return dict(answer, model="base" if slot == 0 else "small")
            return dict(id_slot=int(path.split("/")[2][0]), n_erased=10)

        self.http.side_effect = serve
        with IsolatedSlots(SERVER) as client:
            client.request("planner", MESSAGES)
            creator = client.request("creator", MESSAGES)
            self.assertEqual((creator["lora"], creator["model"], creator["scale"]), (1, "small", 0.6))
            self.assertIsNone(client.request("critic", MESSAGES)["lora"])

    def test_route_rejects_mismatch_and_unspecified_adapters(self):
        self._set_routes({"planner": {"model": "q", "lora": 0}})
        info = {"model_alias": "q"}
        disabled = [dict(id=0, scale=0)]
        for props, inventory_lora in [(info, []), ({"model_alias": "bad"}, disabled), (info, [dict(id=0, scale=1)])]:
            self.http.side_effect = [inventory(), props, inventory_lora]
            with self.assertRaises(RuntimeError), IsolatedSlots(SERVER):
                self.fail("bad configuration accepted")
        for model, adapters in [
            ("bad", [dict(id=0, scale=1)]),
            ("q", None),
            ("q", []),
            ("q", disabled),
            ("q", [dict(id=1, scale=1)]),
        ]:
            answer = dict(completion(0, 0), model=model)
            answer["generation_settings"]["lora"] = adapters
            erase = dict(id_slot=0, n_erased=10)
            self.http.side_effect = [inventory(), info, disabled, erase, answer, erase]
            with IsolatedSlots(SERVER) as client:
                with self.assertRaises(RuntimeError):
                    client.request("planner", MESSAGES)
                self.assertEqual(self.http.call_args.args[1], "/slots/0?action=erase")

    def test_revision_routes(self):
        def serve(port, path, body=None):
            model = "primary" if port == 18756 else "other"
            if path == "/slots":
                return inventory()
            if path == "/props":
                return dict(model_alias=model)
            if path == "/lora-adapters":
                return []
            if path == "/apply-template":
                self.assertEqual(port, 18757)
                return dict(prompt="rendered")
            if path == "/completion":
                self.assertEqual(body["id_slot"], 1)
                if port == 18757:
                    self.assertEqual(body["prompt"], "rendered")
                answer = completion(1, 0)
                answer["generation_settings"]["lora"] = []
                return dict(answer, model=model)
            return dict(id_slot=1, n_erased=10)

        self.http.side_effect = serve
        for policy, expected in (
            ("fallback", ["primary", "other", "other"]),
            ("alternate", ["primary", "other", "primary"]),
        ):
            self._set_routes(
                dict(
                    creator=dict(
                        model="primary",
                        switch=policy,
                        secondary=dict(model="other", server=SERVER[:-1] + "7", template="server"),
                    )
                )
            )
            with IsolatedSlots(SERVER) as client:
                self.assertEqual([client.request("creator", MESSAGES, turn=i)["model"] for i in range(3)], expected)
                with self.assertRaises(ValueError):
                    client.request("creator", MESSAGES, turn=1, thinking=4)

    def test_invalid_route_config(self):
        for opts in (
            {"model": ""},
            {"server": "http://remote:1234"},
            {"scale": 0.3},
            {"lora": True},
            {"lora": 0, "scale": 0},
            {"lora": "myadapter"},
            {"server": "https://localhost:80"},
        ):
            self._set_routes({"planner": {"model": "q", **opts}})
            with self.assertRaises(ValueError):
                IsolatedSlots(SERVER)
        self.http.assert_not_called()


@unittest.skipUnless(os.getenv("CODECOMPASS_TEST_SLOT_SERVER"), "requires dedicated llama.cpp")
class LiveSlots(unittest.TestCase):
    def test_two_identical_prompts_on_every_role(self):
        with IsolatedSlots(os.environ["CODECOMPASS_TEST_SLOT_SERVER"]) as client:
            for slot, role in enumerate(ROLES):
                for _ in range(2):
                    out = client.request(role, MESSAGES, ["0", "1"], temperature=slot / 10)
                    self.assertEqual(out["slot"], slot)
                    self.assertIn(out["content"], ["0", "1"])
