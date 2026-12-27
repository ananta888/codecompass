"""Check scope inheritance, reload, speech selection and mobile layout."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--disable-webgl"])
    p = b.new_page(viewport={"width":390,"height":820},is_mobile=True,has_touch=True)
    p.set_default_timeout(5000)
    errors=[]
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.add_init_script("""window.spoken=[];
      Object.defineProperty(window,'speechSynthesis',{value:{
        getVoices:()=>['Online','Local','Premium'].map((name,i)=>({name,voiceURI:name,default:false,lang:'de-DE',localService:i>0})),
        speak:u=>spoken.push([u.voice.name,u.rate,u.text]),cancel(){} }});
      window.SpeechSynthesisUtterance=class{constructor(t){this.text=t}};""")
    p.goto(Path("dist/index.html").resolve().as_uri()+"#guide")
    def field(name):return p.get_by_label(name,exact=True)
    def done():field("Fertig").click()
    def profile():field("Lernprofil").click()
    def level(n):field("Erklärniveau").select_option(str(n))
    p.locator(".pin35").nth(1).click()
    profile()
    level(4)
    field("Notation lesen").check()
    done()
    p.locator(".walkRow").first.click()
    profile()
    expect(field("Notation lesen")).to_be_checked()
    expect(field("Erklärniveau")).to_have_value("-1")
    level(1)
    field("Lean-Code lesen").check()
    done()
    field("Luna").click()
    p.get_by_text("0,2",exact=True).click()
    profile()
    expect(p.locator(".prefs46")).to_contain_text("1 von 1")
    done()
    p.get_by_text("Analyse",exact=True).first.click()
    p.reload()
    profile()
    expect(field("Erklärniveau")).to_have_value("1")
    expect(field("Lean-Code lesen")).to_be_checked()
    p.locator(".scopes46 button").nth(1).click()
    expect(field("Erklärniveau")).to_have_value("4")
    expect(field("Lean-Code lesen")).not_to_be_checked()
    done()
    field("Stimmen").click()
    field("Hörprobe Luna").click()
    assert p.evaluate("spoken[0][0]")=="Premium"
    field("Stimme Luna").select_option(index=3)
    field("Hörprobe Luna").click()
    assert p.evaluate("spoken.at(-1)[0]")=="Online"
    assert p.locator(".prefs46").evaluate("el=>el.scrollWidth<=el.clientWidth")
    done()
    p.reload()
    field("Stimmen").click()
    expect(field("Stimme Luna")).to_have_value('[false,"Online","Online","de-DE"]')
    field("Hörprobe Ananta").click()
    assert p.evaluate("spoken[0][0]")=="Premium"
    assert not errors,errors
    print("Profiles, levels, voice selection OK")
    b.close()
