"""Simulate provider responses without making paid requests or using real keys."""

import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=["--disable-webgl"])
    p = b.new_page(viewport=dict(width=390, height=820), is_mobile=True, has_touch=True)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    calls = []

    def api(route):
        req = route.request
        if not req.url.startswith("https:"):
            return route.continue_()
        if req.method == "OPTIONS":
            return route.fulfill(
                status=204,
                headers={
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Content-Type,Authorization",
                    "Access-Control-Allow-Methods": "POST",
                },
            )
        calls.append((req.url, req.headers.get("authorization"), req.post_data_json))
        route.fulfill(
            json={"choices": [{"message": {"content": "Antwort " + str(len(calls))}}]},
            headers={"Access-Control-Allow-Origin": "*"},
        )

    p.route("**/*", api)
    p.set_default_timeout(7000)
    p.goto(Path("dist/index.html").resolve().as_uri() + "#guide")

    def click(s):
        p.get_by_text(s, exact=True).first.click()

    def field(s):
        return p.get_by_label(s, exact=True)

    expect(p.locator(".walkRow")).to_have_count(5)
    p.locator(".pin35").nth(1).click()
    expect(p.locator(".speech")).to_contain_text("Analysis")
    field("Lernprofil").click()
    field("Erklärniveau").select_option("4")
    field("Notation lesen").check()
    field("Fertig").click()
    click("Zum Chat →")
    for provider, prefix, host in [
        ("DeepSeek", "sk-", "https://api.deepseek.com/"),
        ("OpenRouter", "sk-or-", "https://openrouter.ai/"),
    ]:
        field("Anbieter").select_option(provider)
        key = prefix + "test-placeholder"
        field("API-Schlüssel").fill(key)
        click("Für diesen Tab übernehmen")
        expect(p.get_by_text("Schlüssel entfernen", exact=True)).to_be_visible()
        assert len(calls) == 0
        field("Frage").fill("Was sind Nullstellen?")
        click("Trio · bis zu 3 Anfragen")
        expect(p.locator("cc-chat [role=status]")).to_contain_text("Fertig")
        assert len(calls) == 3
        for i, (url, auth, data) in enumerate(calls):
            assert url.startswith(host) and auth == "Bearer " + key and key not in str(data)
            assert ["Infinity", "Luna", "Ananta"][i] in data["messages"][0]["content"]
            assert "Profi" in data["messages"][0]["content"] and "Notation lesen" in data["messages"][0]["content"]
            payload = json.loads(data["messages"][1]["content"])
            assert "Analysis" in payload["Beleg"]
            if i:
                assert "Antwort " + str(i) in payload["Beiträge"]
        field("Luna").click()
        click("Luna fragen · 1 Anfrage")
        expect(p.locator("cc-chat output")).to_contain_text("Luna · Antwort 4")
        assert not json.loads(calls[-1][-1]["messages"][1]["content"])["Beiträge"]
        assert key not in p.evaluate(
            "JSON.stringify([localStorage,sessionStorage,document.body.innerText,location.href])"
        )
        click("Schlüssel entfernen")
        expect(field("API-Schlüssel")).to_have_value("")
        assert not errors, errors
        print(provider, "OK", flush=True)
        calls.clear()
    b.close()
