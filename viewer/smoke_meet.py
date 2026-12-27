"""Two isolated Chromium instances with real RTCDataChannel and synthetic tickets."""
from pathlib import Path
import sys,os
relay=os.getenv("TEST_RELAY")=="1"
from playwright.sync_api import sync_playwright,expect

with sync_playwright() as pw:
    browsers=[pw.chromium.launch(executable_path=os.getenv("CHROMIUM"),args=["--disable-webgl","--allow-loopback-in-peer-connection"]) for _ in range(2)]
    a,b=[browser.new_page(viewport={"width":1320,"height":820}) for browser in browsers]
    for i,p in enumerate((a,b)):
        print("loading",i,flush=True)
        p.goto(Path("dist/index.html").resolve().as_uri()+"#analysis")
        p.get_by_label("Rolle",exact=True).select_option(str(1 if i else 3))
        p.get_by_label("Modell",exact=True).select_option("mini")
        if len(sys.argv)>1:
            p.get_by_label("Basismodell 0,6B").set_input_files(sys.argv[1])
        p.evaluate("""([i,relay])=>{
          if(!relay)window.pc=new RTCPeerConnection({iceServers:[]});
          window.local=async s=>{await pc.setLocalDescription(s);
            if(pc.iceGatheringState!=='complete')await new Promise(r=>{setTimeout(r,1500);pc.onicegatheringstatechange=()=>{if(pc.iceGatheringState==='complete')r()}});
            return pc.localDescription.toJSON()};
          window.connect=dc=>{
            dc.binaryType='arraybuffer';window.channel=dc;window.abortRoom=new AbortController();
            dc.onopen=()=>window.dispatchEvent(new CustomEvent('codecompass-meet',{detail:{
              room:'Test',ticket:{localPeerId:String(i),remotePeerId:String(1-i),routeEpoch:1,
                validation:'hub-link-ticket-accepted-v1',expiresAtMs:Date.now()+360000},
              data:{get bufferedAmount(){return dc.bufferedAmount},sendOpaque:bytes=>dc.send(bytes)},
              authorized:()=>dc.readyState==='open',revoked:abortRoom.signal,
              receive:f=>{dc.onmessage=e=>f(new Uint8Array(e.data));return ()=>dc.onmessage=null}
            }}));
            dc.onclose=()=>abortRoom.abort()
          };
          if(relay)return; if(i)pc.ondatachannel=e=>connect(e.channel);else connect(pc.createDataChannel('agent'))
        }""",[i,relay])
    if relay:
        for p,other in [(a,b),(b,a)]:
            p.evaluate("""()=>{window.queue=[];connect({readyState:'open',bufferedAmount:0,send:bytes=>queue.push([...bytes])});channel.onopen()}""")
        print("Test transport, no RTC connectivity claim")
    else:
        print("offer",flush=True)
        offer=a.evaluate("async()=>local(await pc.createOffer())")
        print("answer",flush=True)
        answer=b.evaluate("async s=>{await pc.setRemoteDescription(s);return local(await pc.createAnswer())}",offer)
        a.evaluate("s=>pc.setRemoteDescription(s)",answer)
        print("joining",offer["sdp"].count("a=candidate:"),answer["sdp"].count("a=candidate:"),flush=True)
    for p in (a,b):
        p.get_by_text("Zusammenarbeit erlauben").click(timeout=15000)
    def pump(p):
        if relay:
            other=b if p==a else a
            data=p.evaluate("queue.shift()")
            assert data
            other.evaluate("data=>channel.onmessage({data:new Uint8Array(data).buffer})",data)
    def ask(p,text):
        p.get_by_label("Meet-Aufgabe").fill(text)
        p.get_by_text("Aufgabe senden",exact=True).click()
        pump(p)
    def solve(p):
        p.get_by_text("lokal bearbeiten").click()
        print("processing",flush=True)
        p.get_by_text("Antwort freigeben").click(timeout=160000)
        pump(p)
    def read(p):
        expect(p.locator(".received")).to_be_visible(timeout=10000)
        print(p.locator(".received").inner_text(),flush=True)
    print("request",flush=True)
    ask(a,"Was ist eine Primzahl? Gib ein Beispiel.")
    expect(b.get_by_text("Andere Person fragt · ungeprüft")).to_be_visible()
    if len(sys.argv)>1:
        solve(b);read(a)
        a.get_by_text("Vom eigenen Agenten prüfen lassen").click()
        a.get_by_text("Rückmeldung als Folgefrage senden").click(timeout=160000)
        pump(a)
        solve(b);read(a)

    else:
        b.get_by_text("Auftrag abbrechen").click()
        pump(b)
        expect(a.get_by_label("Meet-Aufgabe")).to_be_visible()
    b.evaluate("abortRoom.abort()")
    expect(b.get_by_text("Freigabe beenden")).to_have_count(0)
    print("Room revoke OK")
    for browser in browsers:browser.close()
