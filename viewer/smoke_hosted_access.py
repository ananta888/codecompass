import json, os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
html=Path(os.environ['CC_TEST_HTML']).read_bytes()
base='https://webrtc.ananta.de/codecompass/'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel=os.getenv('CC_TEST_BROWSER','chrome'),args=['--disable-webgl'])
 p=b.new_page(viewport={'width':390,'height':820},is_mobile=True,has_touch=True)
 errors=[];calls=[];auth=[True]
 p.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  url=r.request.url
  if url==base:r.fulfill(status=200,content_type='text/html',body=html)
  elif url==base+'api/auth/session':r.fulfill(json={'authenticated':auth[0],'roles':['user'] if auth[0] else ['guest'],'chat_enabled':True,'factor':5})
  elif url==base+'api/chat/completions':
   calls.append(r.request.post_data_json);r.fulfill(json={'choices':[{'message':{'content':'Testantwort'}}]})
  elif url.startswith('https://openrouter.ai/api/v1/chat/completions'):
   calls.append(r.request.post_data_json);r.fulfill(json={'choices':[{'message':{'content':'Eigene Testantwort'}}]},headers={'Access-Control-Allow-Origin':'*'})
  else:r.abort()
 p.route('**/*',route)
 p.goto(base+'#analysis?node=lean%3ALib%2FGeneral%2FAlgebra%2FDepthBounds.lean%3A37%3A%3Aexists_monomial_max_norm_coeff')
 p.wait_for_timeout(2000)
 if not p.get_by_label('Anbieter',exact=True).is_visible():p.get_by_text('Chat →',exact=True).first.click()
 c=p.locator('cc-chat'); p.get_by_label('Anbieter',exact=True).select_option('OpenRouter')
 expect(c.get_by_text('Gemeinschaft bereit',exact=False)).to_be_visible(timeout=10000)
 one=c.get_by_role('button',name='fragen · 1 Anfrage',exact=False);trio=c.get_by_role('button',name='Trio · bis zu 3 Anfragen',exact=True)
 expect(one).to_be_enabled();expect(trio).to_be_enabled();one.click();expect(c.get_by_text('Fertig · 1 Antwort',exact=True)).to_be_visible()
 trio.click();expect(c.get_by_text('Fertig · 3 Antworten',exact=True)).to_be_visible()
 assert len(calls)==4
 auth[0]=False;one.click();expect(c.get_by_text('Bitte mit deinem Ananta-Konto anmelden.',exact=False).first).to_be_visible()
 assert len(calls)==4
 c.get_by_role('button',name='Eigener API-Schlüssel',exact=True).click()
 expect(one).to_be_disabled()
 c.get_by_label('API-Schlüssel',exact=True).fill('sk-or-synthetic-test')
 c.get_by_role('button',name='Für diesen Tab übernehmen').click();expect(one).to_be_enabled()
 assert not errors,errors
 print('PASS: hosted mobile shared single + trio, no key, guest blocked, own key selection.')
 b.close()
