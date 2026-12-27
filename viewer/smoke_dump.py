"""Open a real portable dump in Chromium and retrieve distant articles."""

import json
import os
import struct
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

source = Path(sys.argv[1]).resolve()
with source.open("rb") as f:
    assert f.read(8) == b"CCWIKI1\n"
    m = json.loads(f.read(struct.unpack("<I", f.read(4))[0]))
titles = list(m["titles"])
queries = sys.argv[2:] or [titles[0], titles[len(titles) // 2], titles[-1]]
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=["--disable-webgl"])
    for width in [390, 1366]:
        page = browser.new_page(viewport=dict(width=width, height=800), is_mobile=width == 390)
        page.set_default_timeout(25000)
        page.goto(Path("dist/index.html").resolve().as_uri() + "#analysis")
        if width == 390:
            page.get_by_text("Chat →", exact=True).first.click()
        panel = page.locator("cc-wiki")
        panel.locator("summary").first.click()
        expect(panel).to_contain_text("Paket bereit")
        picker = panel.get_by_label("Wikipedia-Dump", exact=True)
        picker.set_input_files(str(source))
        expect(panel).to_contain_text("von " + str(m["count"]) + " Artikeln lokal geladen")
        for q in queries:
            panel.get_by_label("Wikipedia durchsuchen").fill(q)
            panel.get_by_text("Suchen", exact=True).click()
            expect(picker).to_be_enabled(timeout=25000)
            expect(panel.locator("button.title").first).to_have_text(q)
            print(width, q, flush=True)
        picker.set_input_files(
            {"name": "test.ccwiki", "mimeType": "application/octet-stream", "buffer": b"CCWIKI1\n\xff\xff\xff\xff"}
        )
        expect(panel).to_contain_text("Ungültiger Index")
        expect(panel.locator("button.title").first).to_have_text(queries[-1])
        page.close()
    browser.close()
