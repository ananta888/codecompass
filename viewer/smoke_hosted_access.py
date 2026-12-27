import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
html=Path(os.environ['CC_TEST_HTML']).read_bytes()
base='https://webrtc.ananta.de/codecompass/'
with sync_playwright() as pw:
 b=pw.chromium.launch(channel=os.getenv('CC_TEST_BROWSER','chrome'),args=['--disable-webgl'])
 for width in [390,1320]:
  p=b.new_page(viewport={'width':width,'height':820},is_mobile=width==390,has_touch=width==390)
  errors=[];calls=[];auth=[True]
  p.on('pageerror',lambda e: errors.append(str(e)))
  def route(r):
   url=r.request.url
   if url==base:r.fulfill(status=200,content_type='text/html',body=html)
   elif url==base+'api/auth/session':r.fulfill(json={'authenticated':auth[0],'roles':['guest'],'chat_enabled':True,'guest_chat_enabled':True,'factor':5,'limits':{'requests':20,'daily_microusd':100000,'global_daily_microusd':1000000,'monthly_microusd':10000000}})
   elif url==base+'api/health':r.fulfill(json={'providers':{x:{'configured':True,'enabled':True} for x in ('openrouter','deepseek','typesafe')},'fish':{'configured':True,'enabled':True}})
   elif url==base+'api/chat/completions':
    calls.append(r.request.post_data_json);r.fulfill(json={'choices':[{'message':{'content':'Testantwort'}}]})
   else:r.abort()
  p.route('**/*',route)
  p.goto(base+'#analysis?node=lean%3ALib%2FGeneral%2FAlgebra%2FDepthBounds.lean%3A37%3A%3Aexists_monomial_max_norm_coeff')
  p.wait_for_timeout(2000)
  p.get_by_role('button',name='KI-Einstellungen',exact=True).click()
  d=p.get_by_role('dialog',name='KI-Einstellungen',exact=True);expect(d).to_be_visible()
  d.get_by_role('button',name='Statusanalyse',exact=True).click();expect(d.get_by_text('Server-Schlüssel bereit (geschützt)').first).to_be_visible()
  expect(d.get_by_text('20 Anfragen · 0.10 USD')).to_be_visible()
  d.get_by_role('button',name='Konfiguration',exact=True).click()
  d.get_by_role('button',name='Budget · DeepSeek',exact=True).click()
  d.get_by_role('button',name='KI-Einstellungen schließen',exact=True).click()
  if not p.get_by_label('KI-Modell Schnellwahl').is_visible():p.get_by_text('Chat →',exact=True).first.click()
  c=p.locator('cc-chat'); q=c.get_by_label('KI-Modell Schnellwahl');expect(q).to_have_value('budget')
  expect(c.get_by_role('button',name='Trio · bis zu 3 Anfragen')).to_be_enabled()
  c.get_by_role('button',name='Trio · bis zu 3 Anfragen').click();expect(c.get_by_text('Fertig · 3 Antworten',exact=True)).to_be_visible()
  assert len(calls)==3 and all(x['provider']=='DeepSeek' for x in calls)
  q.select_option('free');expect(q).to_have_value('free')
  c.get_by_role('button',name='fragen · 1 Anfrage',exact=False).click();expect(c.get_by_text('Fertig · 1 Antwort',exact=True)).to_be_visible()
  assert calls[-1]['model']=='openrouter/free'
  assert not errors,errors
  print('PASS',width,'settings dialog, status, budget trio and free single')
  p.close()
 b.close()
