"""Private fixture only. No running service or real key required."""

import copy
import unittest
from unittest.mock import patch

from codecompass_slice.xerj import Catalog, Provider, Unavailable

KEY = "fixture-key-only"


def payload():
    return dict(
        state={"manifest_hash": "d" * 64},
        nodes=[
            dict(kind="file", file=f"{s}.lean", source_record=dict(sha256=h * 64))
            for s, h in (("Main", "a"), ("Other", "b"))
        ],
        semantic_nodes=[
            dict(
                id=s, file=f"{s}.lean", language="lean", symbol=n, provenance=dict(manifest_hash="d" * 64, line_start=1)
            )
            for s, n in (("Main", "mainBound"), ("Other", "sumEstimate"))
        ],
    )


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.cat = Catalog(payload(), "test", "a" * 40)
        self.p = Provider(self.cat, mode="pilot", key=KEY)
        self.auth = dict(authentication_type="api_key", roles=["cc_symbol_reader"])
        self.count = {"count": 2, "_shards": {"failed": 0}}
        self.hit = [dict(_id=k, _source=d.copy(), _index=self.cat.index) for k, d in self.cat.documents.items()]
        self.reply = {"hits": {"hits": self.hit}, "timed_out": False, "_shards": {"failed": 0}}

    def lookup(self, *answers):
        with patch.object(self.p, "_http", side_effect=answers) as request:
            self.result = self.p.lookup("mainBound", scope=self.cat.scope)
        return request

    def test_scoped_read_only_and_dedup(self):
        self.hit.append(self.hit[0])
        calls = self.lookup(self.auth, self.count, self.reply).call_args_list
        self.assertEqual(
            [x.args[0] for x in calls],
            ["/_security/_authenticate", "/" + self.cat.index + "/_count", "/" + self.cat.index + "/_search"],
        )
        self.assertEqual(self.result["local"], ["Main"])
        self.assertEqual(self.result["selected"], ["Main", "Other"])

    def test_shadow(self):
        self.p = Provider(self.cat, mode="shadow", key=KEY)
        self.lookup(self.auth, self.count, self.reply)
        self.assertEqual(self.result["provider"], ["Main", "Other"])
        self.assertEqual(self.result["selected"], ["Main"])

    def test_no_access_by_default(self):
        self.p = Provider(self.cat)
        self.lookup().assert_not_called()
        self.assertEqual(self.result["status"], "disabled")
        with self.assertRaises(PermissionError):
            self.p.lookup("mainBound", scope=("other", *self.cat.scope[1:]))
        with self.assertRaises(ValueError):
            Provider(self.cat, mode="pilot", key="bad\r\nheader")
        with self.assertRaises(ValueError):
            self.p.lookup("mainBound", scope=self.cat.scope, limit=51)

    def test_unauthorized_and_circuit(self):
        self.assertEqual(self.lookup(dict(self.auth, roles=["admin"])).call_count, 1)
        self.assertEqual(self.result["status"], "unauthorized")
        self.lookup().assert_not_called()
        self.assertEqual(self.result["status"], "circuit_open")

    def test_foreign_response_is_rejected_atomically(self):
        for field, bad in [("_source", dict(terms="trust me")), ("_index", "other"), ("_id", "unknown")]:
            self.p = Provider(self.cat, mode="pilot", key=KEY)
            response = copy.deepcopy(self.reply)
            response["hits"]["hits"][1][field] = bad
            self.lookup(self.auth, self.count, response)
            self.assertEqual(self.result["status"], "stale_or_foreign")
            self.assertEqual(self.result["provider"], [])
            self.assertEqual(self.result["selected"], ["Main"])

    def test_empty_stale_and_transport(self):
        self.lookup(self.auth, self.count, dict(self.reply, hits={"hits": []}))
        self.assertEqual(self.result["status"], "empty")
        for side, status in [
            ([TimeoutError()], "timeout"),
            ([Unavailable("rate_limited")], "rate_limited"),
            ([self.auth, dict(self.count, count=1)], "stale_or_foreign"),
            ([self.auth, self.count, dict(self.reply, timed_out=True)], "partial"),
            ([self.auth, self.count, {"timed_out": False}], "invalid_or_unavailable"),
        ]:
            self.p = Provider(self.cat, mode="pilot", key=KEY)
            self.lookup(*side)
            self.assertEqual(self.result["status"], status)
            self.assertEqual(self.result["selected"], ["Main"])

    def test_no_redirects(self):
        with patch("http.client.HTTPConnection") as ctor:
            ctor.return_value.getresponse.return_value.status = 302
            result = self.p.lookup("mainBound", scope=self.cat.scope)
            self.assertEqual(result["status"], "unavailable")
            ctor.assert_called_once_with("127.0.0.1", 9200, timeout=2)
            ctor.return_value.request.assert_called_once()
            ctor.return_value.close.assert_called_once()

    def test_revision_and_source_changes(self):
        other = Catalog(payload(), "test", "b" * 40)
        self.assertNotEqual(self.cat.index, other.index)
        self.assertEqual(len(list(self.cat.bulk())), 4)
        bad = payload()
        bad["semantic_nodes"][0]["provenance"]["manifest_hash"] = "e" * 64
        with self.assertRaises(ValueError):
            Catalog(bad, "test", "a" * 40)
