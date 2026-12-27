"""Generate real browser answers, with individual model loading timings."""
import os,sys,json
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 for name in sys.argv[2:]:
    browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--disable-webgl'])
    try:
        p=browser.new_page()
        p.on("pageerror",lambda e:print(e,file=sys.stderr))
        p.goto(Path('dist/benchmark.html').resolve().as_uri())
        p.locator('#model').set_input_files(sys.argv[1])
        if name!='base':p.locator('#adapter').set_input_files(name)
        p.locator('#go').click()
        p.locator('#result[data-done=yes]').wait_for(timeout=900000)
        rows=p.locator('#result').text_content()
        print(rows,end='',flush=True)
        assert all('answer' in json.loads(x) for x in rows.splitlines())
    finally:browser.close()
