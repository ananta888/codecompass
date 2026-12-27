"""Public gateway Origin regression. The test deliberately has no auth cookie.
The UI is allowed to send by a synthetic session response; the actual gateway
must return 401 login_required, never 403 origin_denied. No model request.
"""
import json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
base='https://webrtc.ananta.de/codecompass/'
html=Path(os.environ['CC_TEST_HTML']).read_bytes()
with sync_playwright() as pw:
 for engine in ['chromium','firefox']:
  browser=getattr(pw,engine).launch(headless=True,**({'channel':'chrome'} if engine=='chromium' and os.name=='nt' else {}))
  page=browser.new_page(viewport={'width':390,'height':820})
  hits=[]
  page.route(base,lambda r:r.fulfill(status=200,content_type='text/html',body=html))
  page.route(base+'api/auth/session',lambda r:r.fulfill(json={'authenticated':True,'roles':['guest'],'chat_enabled':True,'guest_chat_enabled':True,'guest_inference_enabled':True,'factor':5,'limits':{'requests':20,'daily_microusd':100000}}))
  page.goto(base+'#analysis?node=lean%3ALib%2FGeneral%2FAlgebra%2FDepthBounds.lean%3A37%3A%3Aexists_monomial_max_norm_coeff',wait_until='domcontentloaded',timeout=60000)
  q=page.get_by_label('KI-Modell Schnellwahl')
  if not q.is_visible():page.get_by_text('Chat →',exact=True).first.click()
  for mode in ['budget','free']:
   q.select_option(mode)
   btn=page.locator('cc-chat').get_by_role('button',name='fragen · 1 Anfrage',exact=False)
   expect(btn).to_be_enabled(timeout=20000)
   with page.expect_response(lambda r:r.url==base+'api/chat/completions',timeout=20000) as event:btn.click()
   response=event.value
   assert response.status==401,(engine,mode,response.status,response.text())
   assert response.json()['error']=='login_required'
   expect(page.locator('cc-chat [role=status]')).to_contain_text('Ananta-Konto anmelden')
   expect(q).to_have_value(mode)
   print(engine,mode,'401 login_required as expected, no fallback',flush=True)
  browser.close()
