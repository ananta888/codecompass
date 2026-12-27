"""Run against the offline Lean build with Playwright and WebGL."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"), args=["--enable-unsafe-swiftshader", "--use-angle=swiftshader"]
    )
    page = browser.new_page(viewport={"width": 1360, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: errors.append(req.url) if req.url.startswith(("http:", "https:")) else None)
    page.goto(Path("dist/index.html").resolve().as_uri())
    page.set_default_timeout(45000)

    def click(text):
        page.get_by_text(text, exact=True).first.click()

    def check():
        assert not errors, errors[:3]
        assert "Failed to load" not in page.locator("body").first.inner_text()

    page.locator(".cc-label").first.wait_for()
    check()
    click("Vernetzung")
    click("Geführter Weg")
    for j in range(4):
        click("Weiter ›")
    assert "primeError" in page.locator(".detail-title").first.inner_text()
    page.get_by_label("Verweise", exact=False).first.uncheck()
    assert "0 Kanten" in page.locator("summary").first.inner_text()
    page.get_by_label("Verweise", exact=False).first.check()
    click("ζ Zeta-Fläche")
    click("Nullstelle 3")
    page.locator("zeta-layer").get_by_text("25.01086",exact=False).wait_for()
    click("ζ Zeta-Fläche")
    page.locator("summary").first.click()
    click("Simple List")
    click("2D Graph")
    page.locator("app-graph-2d-view canvas").first.wait_for()
    click("3D Graph")
    page.locator("summary").first.click()
    page.locator("app-graph-3d-view canvas").first.wait_for()
    check()
    print("Guide, filters, zeta, 2D and 3D OK", flush=True)
    if os.getenv("FULL"):
        click("Gesamtgraph")
        page.get_by_text("11040 Knoten · 66753 Kanten", exact=False).last.wait_for()
        page.wait_for_timeout(4500)
        check()
        print(page.locator("summary").first.inner_text(), flush=True)
        page.screenshot(path="/tmp/view5.png")
        click("Domänen")
    page.set_viewport_size({"width": 390, "height": 820})
    click("Geführter Weg")
    click("Weiter ›")
    click("A+")
    click("Chat öffnen")
    page.locator(".gv-detail cc-chat").wait_for(state="visible")
    assert page.get_by_role("button", name="Fragen", exact=True).is_disabled()
    click("Chat zu")
    page.locator("header input").set_input_files("example.json")
    page.get_by_text("Bestellungen · Demoprojekt", exact=False).wait_for()
    page.get_by_label("Domäne wählen").select_option(label="Web")
    page.wait_for_timeout(500)
    check()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    print("Import, mobile layout OK")
    browser.close()
