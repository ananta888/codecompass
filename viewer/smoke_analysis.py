import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    for i in [1, 0]:
        b = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM"),
            args=["--disable-webgl"] if i else ["--enable-unsafe-swiftshader", "--use-angle=swiftshader"],
        )
        p = b.new_page(viewport=dict(width=390 if i else 1320, height=820), is_mobile=bool(i), has_touch=True)
        p.set_default_timeout(10000)
        err = []
        p.on("pageerror", lambda e: err.append(str(e)))
        p.goto(Path("dist/index.html").resolve().as_uri() + "#guide")

        def click(s):
            p.get_by_text(s, exact=True).first.click()

        def shot(j):
            p.wait_for_timeout(450)
            print(i, j, p.url[-70:], err, flush=True)
            assert not err

        p.locator(".pin35").nth(1).click()
        expect(p.locator(".speech")).to_contain_text("Analysis")
        click("Analyse")
        shot(0)
        expect(p.locator(".inspect h2")).to_have_text("Analysis")
        p.locator(".hit40 button").first.click()
        p.locator(".hit40 button").first.click()
        p.locator(".hit40 button").first.click()
        expect(p.locator(".inspect h2")).to_have_text("gaussianMonomial")
        shot(1)
        p.get_by_label("Analysewerkzeug").select_option("corpus")
        p.get_by_label("In Analyse suchen").fill("riemannHypothesis")
        p.locator(".hit40").first.get_by_text("+ Beleg",exact=True).click()
        if i:
            click("Chat →")
        click("Belegvorschau · 1 zusätzlich")
        expect(p.locator("div.refs40 button")).to_have_count(1)
        shot(2)
        p.reload()
        expect(p.locator(".inspect h2")).to_have_text("gaussianMonomial")
        shot(3)
        b.close()
