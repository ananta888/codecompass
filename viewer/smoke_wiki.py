"""Desktop/mobile GraphRAG regression. Mock provider and synthetic articles, no API key."""
import hashlib
import json
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright


def article(title, link, rev):
    return dict(title=title, revision=str(rev), url=f"https://de.wikipedia.org/w/index.php?oldid={rev}",
                license="CC BY-SA 4.0", attribution="Synthetische Testdaten", categories=["Mathematik"],
                links=[link] if link else [], sections=[dict(heading="Test", text=title+" im Test.")])


def file(name, data):
    return {"name": name, "mimeType": "application/json", "buffer": json.dumps(data).encode()}


pack = file("part-00000.json", {"version": 1, "articles": [article("Monom", "Koeffizient", 1), article("Koeffizient", "", 2)]})
part = dict(file=pack["name"], count=2, sha256=hashlib.sha256(pack["buffer"]).hexdigest())
manifest = file("manifest.json", dict(version=1, count=2, shards=[part], titles={"Monom": 0, "Koeffizient": 0}))

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=["--disable-webgl","--disable-dev-shm-usage"])
    for mobile in [True, False]:
        page = browser.new_page(viewport=dict(width=390 if mobile else 1320, height=820), is_mobile=mobile)
        page.set_default_timeout(10000)
        errors, calls = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def api(route):
            req = route.request
            headers = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "Authorization,Content-Type"}
            if req.method == "OPTIONS":
                return route.fulfill(status=204, headers=headers)
            calls.append(req.post_data_json["messages"])
            route.fulfill(json={"choices": [{"message": {"content": "Antwort [W1]"}}]}, headers=headers)

        page.route("https://api.deepseek.com/**", api)
        html = Path(os.getenv("VIEWER_HTML", "dist/index.html")).resolve()
        base = "https://test.example/codecompass/"
        if not mobile:
            page.route(base, lambda r:r.fulfill(path=html,content_type="text/html"))
            page.route(base+"wiki/current/manifest.json", lambda r:r.fulfill(body=manifest["buffer"],content_type="application/json"))
            page.route(base+"wiki/current/part-00000.json", lambda r:r.fulfill(body=pack["buffer"],content_type="application/json"))
        page.goto((html.as_uri() if mobile else base) + "#analysis")
        if mobile:
            page.get_by_text("Chat →", exact=True).click()
        wiki = page.locator("cc-wiki")
        wiki.locator("summary").first.click()
        if page.locator("#mathwiki").count() and page.locator("#mathwiki").text_content():
            expect(wiki).to_contain_text("Paket bereit")
        if not mobile:
            wiki.get_by_text("Server-Index", exact=True).click()
            expect(wiki).to_contain_text("2 von 2 Artikeln lokal geladen")
        upload = page.get_by_label("Wikipedia-Paket", exact=True)
        upload.set_input_files([pack, manifest])
        expect(wiki).to_contain_text("2 Artikel")
        bad = file("part-00000.json", {"version": 1, "articles": []})
        upload.set_input_files([bad, manifest])
        expect(wiki).to_contain_text("Prüfsumme")
        expect(wiki).to_contain_text("2 Artikel")
        page.get_by_label("Frage", exact=True).fill("Was ist ein Monom?")
        expect(wiki.locator(".title").first).to_have_text("Monom")
        expect(wiki).to_contain_text("Verknüpft mit Monom")
        wiki.locator(".card summary").first.click()
        wiki.locator(".edge").first.click()
        expect(wiki.locator(".title").first).to_have_text("Koeffizient")
        page.get_by_label("Wikipedia automatisch nutzen").check()
        if page.get_by_label("KI-Einstellungen öffnen").count():
            page.get_by_label("KI-Einstellungen öffnen").click()
            page.get_by_role("button", name="Eigene Schlüssel", exact=True).click()
        page.get_by_label("Anbieter", exact=True).select_option("DeepSeek")
        if not page.get_by_label("API-Schlüssel", exact=True).count():
            page.get_by_role("button",name="Eigener API-Schlüssel",exact=True).click()
        page.get_by_label("API-Schlüssel", exact=True).fill("sk-fake-wiki-test")
        page.get_by_text("Für diesen Tab übernehmen").click()
        if page.get_by_label("KI-Einstellungen schließen").is_visible():
            page.get_by_label("KI-Einstellungen schließen").click()
        page.get_by_text("Trio · bis zu 3 Anfragen").click()
        expect(page.locator("cc-chat [role=status]")).to_contain_text("Fertig")
        assert len(calls) == 3
        for messages in calls:
            evidence = json.loads(messages[1]["content"])["Beleg"]
            assert "[0]" in evidence and "[W1] Wikipedia · Koeffizient" in evidence
        expect(page.locator("cc-chat a").filter(has_text="[W1]")).to_have_attribute("href", "https://de.wikipedia.org/w/index.php?oldid=2")
        page.get_by_label("Wikipedia automatisch nutzen").uncheck()
        page.get_by_text("Ananta fragen · 1 Anfrage").click()
        expect(page.locator("cc-chat [role=status]")).to_contain_text("Fertig")
        assert len(calls) == 4 and "[W1]" not in json.loads(calls[-1][1]["content"])["Beleg"]
        assert not errors, errors
        print("GraphRAG, citations, trio, opt-out OK", "mobile" if mobile else "desktop")
        page.close()
    browser.close()
