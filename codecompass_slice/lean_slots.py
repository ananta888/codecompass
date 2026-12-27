"""Role-pinned inference on a dedicated, local llama.cpp server.

Launch with --parallel 5 --no-kv-unified --cache-ram 0 --slots and
--slot-save-path pointing to an empty private directory (required for erase).
The server does not advertise its KV allocator or RAM cache flags over HTTP.
Use a dedicated process and do not point unrelated clients at this server.
"""

import http.client
import json
import math
import os
import re
from pathlib import Path
from threading import Lock

from .lean_local import chatml, port_from_url

ROLES = ("planner", "creator", "critic", "verifier", "finalizer")
# Serialize erase -> completion -> erase for each role even across concurrent
# benchmark questions. Different roles can be in flight at the same time.
_LOCKS = tuple(Lock() for _ in ROLES)


def _http(port, path, data=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=360)
    try:
        if data is None:
            conn.request("GET", path)
        else:
            conn.request("POST", path, json.dumps(data), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local llama.cpp {path} HTTP {response.status}. Check --slots and --slot-save-path")
        return json.loads(response.read(2_000_000))
    finally:
        conn.close()


def _erase(port, slot):
    result = _http(port, f"/slots/{slot}?action=erase", {})
    erased = result.get("n_erased")
    if type(result.get("id_slot")) is not int or result["id_slot"] != slot or type(erased) is not int or erased < 0:
        raise RuntimeError(f"Invalid erase acknowledgement for slot {slot}")
    return erased


def _routes(default_port, raw=None):
    """Only operator-controlled configuration may select endpoints or adapters."""
    if raw is None:
        path = os.getenv("CODECOMPASS_ROLE_ROUTES")
        if path is None:
            return {}
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.keys() - set(ROLES):
        raise ValueError("Invalid role routes")

    def parse(role, route):
        if not isinstance(route, dict) or route.keys() - {"server", "model", "lora", "scale", "template"}:
            raise ValueError(f"Unknown route settings for {role}")
        alias = route.get("model")
        if not isinstance(alias, str) or not alias.strip():
            raise ValueError(f"Require model alias for {role}")
        port = default_port
        if "server" in route:
            if not isinstance(route["server"], str):
                raise ValueError(f"Invalid server for {role}")
            port = port_from_url(route["server"])
        if "lora" in route:
            if type(route["lora"]) is not int or route["lora"] < 0:
                raise ValueError(f"Invalid adapter ID for {role}")
            scale = route.get("scale", 1.0)
            if type(scale) not in (int, float) or not math.isfinite(scale) or scale == 0:
                raise ValueError(f"Invalid adapter scale for {role}")
        elif "scale" in route:
            raise ValueError("Scale requires a LoRA adapter")
        template = route.get("template", "qwen3")
        if template not in ("qwen3", "server", "dory2"):
            raise ValueError("Invalid template")
        return dict(port=port, model=alias, lora=route.get("lora"), scale=route.get("scale", 1.0), template=template)

    routes = {}
    for role, entry in raw.items():
        if not isinstance(entry, dict):
            raise ValueError("Invalid route")
        entry = entry.copy()
        secondary = entry.pop("secondary", None)
        switch = entry.pop("switch", "fallback")
        if switch not in ("fallback", "alternate") or (switch == "alternate" and secondary is None):
            raise ValueError("Invalid switch policy")
        primary = parse(role, entry)
        if secondary is not None:
            alt = parse(role, secondary)
            if alt == primary or role == "planner":
                raise ValueError("Require a distinct secondary for a role with revisions")
            primary.update(secondary=alt, switch=switch)
        routes[role] = primary
    return routes


def _inventory(port):
    slots = _http(port, "/slots")
    if not isinstance(slots, list) or not all(isinstance(s, dict) and type(s.get("id")) is int for s in slots):
        raise RuntimeError("Invalid llama.cpp slot inventory")
    ids = {s["id"] for s in slots}
    if len(ids) != len(slots) or not ids.issuperset(range(len(ROLES))):
        raise RuntimeError("Need five separate llama.cpp slots (0-4)")


def _adapters(port):
    # A missing per-request list uses llama.cpp's global values. Only allow
    # globally disabled adapters and never POST to /lora-adapters.
    adapters = _http(port, "/lora-adapters")
    if not isinstance(adapters, list):
        raise RuntimeError("Missing LoRA inventory")
    for i, adapter in enumerate(adapters):
        if (
            not isinstance(adapter, dict)
            or type(adapter.get("id")) is not int
            or adapter["id"] != i
            or type(adapter.get("scale")) not in (int, float)
            or adapter["scale"] != 0
            or adapter.get("alora_invocation_tokens")
        ):
            raise RuntimeError("Require standard LoRA adapters with zero global scales")
    return range(len(adapters))


def _check_route(payload, route, expected):
    if route and payload.get("model") != route["model"]:
        raise RuntimeError("Unexpected response model")
    actual = payload.get("generation_settings", {}).get("lora")
    if not isinstance(actual, list) or len(actual) != len(expected):
        raise RuntimeError("Missing per-request adapter acknowledgement")
    seen = set()
    for entry in actual:
        if not isinstance(entry, dict):
            raise RuntimeError("Malformed adapter acknowledgement")
        i, scale = entry.get("id"), entry.get("scale")
        if (
            type(i) is not int
            or i in seen
            or i not in range(len(expected))
            or type(scale) not in (int, float)
            or not math.isclose(scale, expected[i]["scale"], rel_tol=1e-6)
        ):
            raise RuntimeError("Unexpected adapter acknowledgement")
        seen.add(i)


class IsolatedSlots:
    def __init__(self, server, *, routes=None):
        self.port = port_from_url(server)
        self.routes = _routes(self.port, routes)
        self.active = False

    def __enter__(self):
        if self.active:
            raise RuntimeError("Slot session already active")
        self.adapters = {}
        endpoints = [self.routes.get(role, {"port": self.port}) for role in ROLES]
        endpoints.extend(r["secondary"] for r in self.routes.values() if "secondary" in r)
        for port in sorted({r["port"] for r in endpoints}):
            _inventory(port)
            if self.routes:
                routes = [r for r in endpoints if r["port"] == port and "model" in r]
                if routes:
                    alias = _http(port, "/props").get("model_alias")
                    if any(r["model"] != alias for r in routes):
                        raise RuntimeError("Wrong model alias on role server")
                self.adapters[port] = _adapters(port)
                if any(r["lora"] is not None and r["lora"] not in self.adapters[port] for r in routes):
                    raise RuntimeError("Requested LoRA adapter is unavailable")
        self.active = True
        return self

    def __exit__(self, *exc):
        self.active = False

    def request(self, role, messages, choices=None, *, limit=235, temperature=0, thinking=0, turn=0):
        if not self.active:
            raise RuntimeError("Inactive slot session")
        slot = ROLES.index(role)
        if type(temperature) not in (int, float) or not 0 <= temperature <= 2:
            raise ValueError("Temperature must be in [0,2]")
        if type(limit) is not int or limit < 1:
            raise ValueError("Expected positive token limit")
        data = dict(
            id_slot=slot,
            prompt=chatml(messages),
            cache_prompt=False,
            temperature=temperature,
            n_predict=limit,
            seed=42,
            stop=["<|im_end|>", "<|endoftext|>"],
        )
        if choices is not None:
            digits = list(choices)
            if not digits or not all(isinstance(d, str) and re.fullmatch("[0-9]", d) for d in digits):
                raise ValueError("Expected single-digit choices")
            data.update(grammar="root ::= [" + "".join(digits) + "]", n_predict=1)
        route = self.routes.get(role, {})
        if type(turn) is not int or not 0 <= turn <= 3:
            raise ValueError("Invalid revision round")
        if "secondary" in route and turn and (route["switch"] == "fallback" or turn % 2):
            route = route["secondary"]
        port = route.get("port", self.port)
        if route.get("template") in ("server", "dory2"):
            if thinking:
                raise ValueError("Qwen3 thinking requires the Qwen3 template")
            rendered = _http(
                port, "/apply-template", {"messages": messages, "chat_template_kwargs": {"enable_thinking": False}}
            )
            prompt = rendered.get("prompt")
            if not isinstance(prompt, str) or not prompt.strip() or prompt.rstrip().endswith("<think>"):
                raise RuntimeError("Need a non-thinking server chat template")
            if route["template"] == "dory2":
                expected = data["prompt"].removesuffix("\n\n</think>\n\n") + "</think>"
                if prompt != expected:
                    raise RuntimeError("Unexpected Dory 2.0 non-thinking template")
                data.update(top_k=0, top_p=0.95, min_p=0.0, repeat_penalty=1.0)
            data["prompt"] = prompt
        if self.routes:
            data["lora"] = [
                dict(id=i, scale=route["scale"] if i == route.get("lora") else 0.0) for i in self.adapters[port]
            ]
        if type(thinking) is not int or not 0 <= thinking <= 1024:
            raise ValueError("Invalid thinking budget")
        with _LOCKS[slot]:
            if not thinking:
                return self._generate(route, port, slot, data)
            # Qwen3 ChatML. Use two fresh passes so a digit grammar only constrains the verdict.
            prefix = data["prompt"].removesuffix("\n\n</think>\n\n")
            if not prefix.endswith("<think>"):
                raise RuntimeError("Unexpected thinking template")
            scratch = dict(data, prompt=prefix + "\n", n_predict=thinking, stop=["</think>", *data["stop"]])
            scratch.pop("grammar", None)
            first = self._generate(route, port, slot, scratch)
            note = first.pop("content")
            if "<|" in note or "<think>" in note or "</think>" in note:
                raise RuntimeError("Invalid thinking boundary")
            data["prompt"] = prefix + "\n" + note + "\n</think>\n\n"
            result = self._generate(route, port, slot, data)
            if "<think>" in result["content"] or "</think>" in result["content"]:
                raise RuntimeError("Unexpected thinking marker in final answer")
            for key in ("tokens_predicted", "tokens_evaluated"):
                result[key] += first[key]
            return dict(
                result, thinking_tokens=first["tokens_predicted"], thinking_capped=first["stop_type"] == "limit"
            )

    def _generate(self, route, port, slot, data):
        role = ROLES[slot]
        temperature = data["temperature"]
        _erase(port, slot)
        try:
            payload = _http(port, "/completion", data)
        finally:
            erased = _erase(port, slot)
        if type(payload.get("id_slot")) is not int or payload["id_slot"] != slot:
            raise RuntimeError(f"Wrong llama.cpp slot for {role}")
        cached = payload.get("timings", {}).get("cache_n")
        if type(cached) is not int or cached != 0 or erased == 0:
            raise RuntimeError(f"Cannot confirm fresh KV state for {role}")
        actual = payload.get("generation_settings", {}).get("temperature")
        if type(actual) not in (int, float) or not math.isclose(actual, temperature, abs_tol=1e-6):
            raise RuntimeError(f"Unexpected temperature for {role}")
        if payload.get("truncated") is not False:
            raise RuntimeError("Missing or truncated model input")
        metadata = {}
        if self.routes:
            _check_route(payload, route, data["lora"])
            if route:
                metadata["model"] = route["model"]
                metadata["template"] = route["template"]
                metadata["lora"] = route["lora"]
                if route["lora"] is not None:
                    metadata["scale"] = route["scale"]
        if "<think>" in payload["content"] or "</think>" in payload["content"]:
            raise RuntimeError("Unexpected thinking boundary")
        return dict(
            slot=slot,
            **metadata,
            **{k: payload[k] for k in ("content", "tokens_evaluated", "tokens_predicted", "stop_type")},
        )
