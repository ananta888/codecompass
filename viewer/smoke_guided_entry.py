import os,urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
html=Path(os.environ['CC_TEST_HTML']).read_bytes()
base='https://webrtc.ananta.de/codecompass/'
ids=['lean:Lib/General/Algebra/DepthBounds.lean:16::HasLargeSplit.mono','lean:Lib/Analytic/DirichletTheta/MellinTheta.lean:16::gaussianMonomial','lean:Lib/General/Algebra/DepthBounds.lean:26::IsCarriedBy','lean:Main.lean:4::riemannHypothesis','lean:Lib/Adelic/Adeles/AdditiveCharBasic.lean:15::isOfFinOrder_ψf']
with sync_playwright() as pw:
 b=pw.chromium.launch(channel=os.getenv('CC_TEST_BROWSER','chrome'),args=['--disable-webgl'])
 for width in [390,1320]:
  p=b.new_page(viewport={'width':width,'height':820},is_mobile=width==390,has_touch=width==390)
  p.set_default_timeout(10000);errors=[]
  p.on('pageerror',lambda e: errors.append(str(e)))
  def route(r):
   if r.request.url==base:r.fulfill(status=200,content_type='text/html',body=html)
   elif r.request.url==base+'api/auth/session':r.fulfill(json={'authenticated':False,'roles':['guest'],'chat_enabled':True,'guest_chat_enabled':True,'guest_inference_enabled':True,'factor':5})
   else:r.abort()
  p.route('**/*',route)
  def open_topic(node):
   p.goto(base+'#analysis?node='+urllib.parse.quote(node,safe=''))
   expect(p.locator('.inspect h2')).to_have_text(node.split('::')[-1])
  open_topic(ids[0])
  box=p.locator('.inspect .refs40').first
  expect(box).to_contain_text('zehn Plätze')
  for i,node in enumerate(ids):
   open_topic(node);box=p.locator('.inspect .refs40').first
   expect(box.get_by_text('Ananta · Lernschritt',exact=True)).to_be_visible()
   expect(box.get_by_text('Infinity · Lernschritt',exact=True)).to_be_visible()
   expect(box.get_by_text('Luna · Lernschritt',exact=True)).to_be_visible()
   if i<4:expect(box).to_contain_text('Quelltextgestützte Lernhilfe')
   else:expect(box).to_contain_text('Noch keine einzeln kuratierte Erklärung')
   if box.locator('details').last.get_attribute('open') is None:box.get_by_text('Luna · Verständnisfrage' if i<4 else 'Luna · Fachgebietsübung',exact=True).click()
   box.locator('details').last.get_by_role('button').first.click()
   expect(box.get_by_text('Richtig!',exact=False)).to_be_visible()
  open_topic(ids[0])
  p.get_by_role('button',name='Lernprofil',exact=True).click()
  p.get_by_label('Erklärniveau').select_option('4')
  p.get_by_role('button',name='Fertig',exact=True).click()
  expect(p.locator('.inspect .refs40').first).to_contain_text('Antitonie')
  assert not errors,errors
  print('PASS',width,'4 curated + 1 index-based guided lesson, quiz, level 5',flush=True)
  p.close()
 b.close()
