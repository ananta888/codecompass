"""Experimental, loopback-only symbol search against a host-approved Lean snapshot."""

import hashlib
import http.client
import json
import re
import threading
import time
from pathlib import PurePosixPath

from .retrieval import Retrieval, words

VERSION = "1.0.0-rc.107"


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _fields(items):
    result = dict(items)
    if len(items) != len(result):
        raise ValueError("ambiguous response")
    return result


class Catalog:
    """Construct only from the host's approved snapshot, never from a provider response."""

    def __init__(self, payload, workspace, revision):
        manifest = payload["state"]["manifest_hash"]
        if not (
            re.fullmatch("[a-zA-Z0-9._/-]{1,120}", workspace)
            and re.fullmatch("[a-f0-9]{40}", revision)
            and re.fullmatch("[a-f0-9]{64}", manifest)
        ):
            raise ValueError("invalid scope")
        self.base = Retrieval(payload)
        self.sources = {}
        self.documents = {}
        self.scope = (workspace, revision, manifest)
        for node in payload["semantic_nodes"]:
            if node["language"] != "lean":
                continue
            path = node["file"]
            prov = node["provenance"]
            file_hash = self.base.digests.get(path)
            line = prov["line_start"]
            if (
                prov["manifest_hash"] != manifest
                or not re.fullmatch("[a-f0-9]{64}", file_hash or "")
                or PurePosixPath(path).is_absolute()
                or ".." in PurePosixPath(path).parts
                or "\\" in path
                or not path.endswith(".lean")
                or type(line) is not int
                or line < 1
            ):
                raise ValueError("unbound source")
            source = dict(
                workspace=workspace,
                revision=revision,
                manifest=manifest,
                path=path,
                line=line,
                sha256=file_hash,
                id=node["id"],
                symbol=node["symbol"],
                source_class="source_of_truth",
            )
            key = _digest(source)
            if key in self.sources or node["id"] not in self.base.rows:
                raise ValueError("duplicate or unknown source")
            self.sources[key] = source
            self.documents[key] = {"terms": " ".join(sorted(words(node["symbol"]))), "binding": key}
        if not self.sources or len(self.base.rows) != len(self.sources):
            raise ValueError("requires a unique Lean-only index")
        self.index = "cc-lean-" + _digest(self.documents)

    def bulk(self):
        """Generate NDJSON for a separate, explicitly authorized indexer."""
        for key, doc in sorted(self.documents.items()):
            yield json.dumps({"create": {"_index": self.index, "_id": key}})
            yield json.dumps(doc, ensure_ascii=False)

    def local(self, question):
        hits, _, _ = self.base.lookup(question, 50)
        return [r["id"] for rows in hits.values() for r in rows]


class Unavailable(Exception):
    pass


class Provider:
    """Read-only shadow/pilot channel. Only the host controls endpoint, scope, mode and key."""

    def __init__(self, catalog, *, mode="off", port=9200, key="", timeout=2):
        if mode not in ("off", "shadow", "pilot") or type(port) is not int or not 1024 <= port <= 65535:
            raise ValueError("invalid mode or port")
        if not 0.05 <= timeout <= 5:
            raise ValueError("invalid timeout")
        if mode != "off" and not re.fullmatch("[A-Za-z0-9+/=_-]{12,512}", key):
            raise ValueError("scoped key required")
        self.catalog, self.mode, self.port, self.key, self.timeout = catalog, mode, port, key, timeout
        self.lock = threading.BoundedSemaphore(2)
        self.retry_after = 0

    def _http(self, path, body=None):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            client.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body),
                {"Authorization": "ApiKey " + self.key, "Content-Type": "application/json"},
            )
            response = client.getresponse()
            if response.status != 200:
                raise Unavailable(
                    {401: "unauthorized", 403: "unauthorized", 404: "missing_index", 429: "rate_limited"}.get(
                        response.status, "unavailable"
                    )
                )
            data = response.read(65537)
            if len(data) > 65536:
                raise Unavailable("oversize")
            result = json.loads(data, object_pairs_hook=_fields)
            if not isinstance(result, dict):
                raise Unavailable("invalid_response")
            return result
        finally:
            client.close()

    def _search(self, query, limit):
        auth = self._http("/_security/_authenticate")
        if auth.get("authentication_type") != "api_key" or auth.get("roles") != ["cc_symbol_reader"]:
            raise Unavailable("unauthorized")
        idx = self.catalog.index
        info = self._http("/" + idx + "/_count")
        if info.get("count") != len(self.catalog.documents) or info["_shards"]["failed"] != 0:
            raise Unavailable("stale_or_foreign")
        reply = self._http("/" + idx + "/_search", {"size": limit, "query": {"match": {"terms": query}}})
        if reply.get("timed_out") is not False or reply["_shards"]["failed"] != 0 or "error" in reply:
            raise Unavailable("partial")
        hits = reply["hits"]["hits"]
        if not isinstance(hits, list) or len(hits) > limit:
            raise Unavailable("invalid_response")
        accepted = {}
        for hit in hits:
            key = hit["_id"]
            if hit["_index"] != idx or key not in self.catalog.sources or hit["_source"] != self.catalog.documents[key]:
                raise Unavailable("stale_or_foreign")
            accepted[key] = self.catalog.sources[key]["id"]
        return list(accepted.values())

    def lookup(self, question, *, scope, limit=5):
        if scope != self.catalog.scope:
            raise PermissionError("scope mismatch")
        if (
            type(limit) is not int
            or not 1 <= limit <= 50
            or not isinstance(question, str)
            or not question.strip()
            or len(question) > 512
        ):
            raise ValueError("invalid query or limit")
        local = self.catalog.local(question)[:limit]
        extra = []
        status = "disabled"
        if self.mode != "off":
            if time.monotonic() < self.retry_after:
                status = "circuit_open"
            elif not self.lock.acquire(blocking=False):
                status = "busy"
            else:
                try:
                    extra = self._search(" ".join(sorted(words(question))), limit)
                    status = "ok" if extra else "empty"
                except Unavailable as e:
                    status = str(e)
                except TimeoutError:
                    status = "timeout"
                except (ValueError, TypeError, KeyError, OSError, http.client.HTTPException, RecursionError):
                    status = "invalid_or_unavailable"
                finally:
                    self.lock.release()
                if status not in {"ok", "empty"}:
                    self.retry_after = time.monotonic() + 5
        # The provider may fill vacant positions. It cannot change the local ordering.
        merged = list(dict.fromkeys(local + extra))[:limit] if self.mode == "pilot" else local
        return dict(status=status, local=local, provider=extra, selected=merged, index=self.catalog.index)
