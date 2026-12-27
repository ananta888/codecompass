"""Browser integration with intercepted OpenRouter, real MP3 decoding, no keys."""
import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

audio = subprocess.check_output([
    "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=300:duration=0.15",
    "-f", "mp3", "pipe:1"
])
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--disable-webgl"])
    p = b.new_page(viewport={"width":390,"height":820},is_mobile=True,has_touch=True)
    p.set_default_timeout(7000)
    errors, calls, pending = [], [], []
    p.on("pageerror",lambda e: errors.append(str(e)))
    p.add_init_script("""window.spoken=[];window.plays=0;
      const start=AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start=function(...args){
        if(this.buffer.duration>0)plays++;return start.apply(this,args)};
      Object.defineProperty(window,'speechSynthesis',{value:{
        getVoices:()=>[{name:'Local',lang:'de-DE',localService:true}],
        speak:u=>{spoken.push(u.text);u.onend()},cancel(){} }});
      window.SpeechSynthesisUtterance=class{constructor(t){this.text=t}};""")
    key="sk-or-fake-browser-test"
    status=200
    def api(route):
        req=route.request
        headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"Authorization,Content-Type"}
        if req.method=="OPTIONS":
            return route.fulfill(status=204,headers=headers)
        if req.url=="https://api.deepseek.com/chat/completions":
            return route.fulfill(json={"choices":[{"message":{"content":"Ein Beispiel."}}]},headers=headers)
        assert req.url=="https://openrouter.ai/api/v1/audio/speech"
        assert req.headers["authorization"]=="Bearer "+key
        body=req.post_data_json
        assert body["model"]=="fish-audio/s3-pro:free" and body["response_format"]=="mp3"
        calls.append(body)
        if status==0:
            pending.append(route)
            return
        if status==-1:
            return route.abort()
        route.fulfill(status=status,content_type="audio/mpeg",body=audio if status==200 else b"invalid",headers=headers)
    p.route("https://**/*",api)
    p.goto(Path("dist/index.html").resolve().as_uri()+"#guide")
    def field(name):return p.get_by_label(name,exact=True)
    def click(name):p.get_by_text(name,exact=True).first.click()
    field("Stimmen").click()
    def enable():
        field("OpenRouter-Sprachschlüssel").fill(key)
        click("Fish für diesen Tab aktivieren")
    enable()
    names=["Ananta","Infinity","Luna"]
    for i,name in enumerate(names):
        field("Hörprobe "+name).click()
        p.wait_for_function("n=>plays===n",arg=i+1)
    ids=[x["voice"] for x in calls]
    assert len(set(ids))==3 and not p.evaluate("spoken.length")
    assert key not in p.evaluate("JSON.stringify([localStorage,sessionStorage,document.body.innerText,location.href])")
    field("Fertig").click()
    click("Zum Chat →")
    field("Anbieter").select_option("DeepSeek")
    field("API-Schlüssel").fill("sk-fake-chat-key")
    click("Für diesen Tab übernehmen")
    click("Trio · bis zu 3 Anfragen")
    expect(p.locator("cc-chat [role=status]")).to_contain_text("Fertig")
    click("Antwort vorlesen")
    p.wait_for_function("plays===6")
    assert [x["voice"] for x in calls[3:]]==[ids[1],ids[2],ids[0]]
    field("Stimmen").click()
    status=0
    field("Hörprobe Luna").click()
    expect(p.locator(".prefs46")).to_contain_text("Fish Audio lädt")
    p.locator(".prefs46").get_by_text("■ Stopp").click()
    for r in pending:r.abort()
    assert not p.evaluate("spoken.length")
    for status in (206,-1,429,401,503):
        click("Fish deaktivieren und Schlüssel löschen")
        enable()
        before=len(calls)
        p.evaluate("spoken.length=0")
        field("Hörprobe Luna").click()
        p.wait_for_function("spoken.length>0")
        assert "Luna" in p.evaluate("spoken.join(' ')") and len(calls)==before+1
        if status==429:
            field("Hörprobe Infinity").click()
            p.wait_for_function("spoken.join(' ').includes('Infinity')")
            assert len(calls)==before+1
    click("Fish deaktivieren und Schlüssel löschen")
    field("Hörprobe Luna").click()
    assert len(calls)==before+1
    assert not errors,errors
    print("MP3, voice IDs, trio order, cancellation, fallback, cooldown, key removal OK")
    base="https://webrtc.example.test/codecompass/"
    html=Path("dist/index.html").read_text().replace("<head>",'<head><meta name="cc-speech" content="session">')
    p.route(base,lambda route:route.fulfill(body=html,content_type="text/html"))
    shared=[]
    def gateway(route):
        assert "authorization" not in route.request.headers
        assert route.request.post_data_json["model"]=="fish-audio/s3-pro:free"
        shared.append(route.request.post_data_json["voice"])
        route.fulfill(status=200,content_type="audio/mpeg",body=audio)
    p.route(base+"api/audio/speech",gateway)
    p.goto(base+"#guide")
    field("Stimmen").click()
    click("Gemeinschaftszugang nutzen")
    field("Hörprobe Ananta").click()
    p.wait_for_function("plays===1")
    assert shared==[ids[0]] and not errors,errors
    print("Shared endpoint, no browser token OK")
    b.close()
