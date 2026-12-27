import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium,firefox}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const html=resolve(process.env.VIEWER_HTML||'dist/index.html');
const wikiDir=resolve(process.env.WIKI_DIR||'wiki_data/seed');
const live=process.env.PUBLIC_TEST==='1';
const root=live?'https://webrtc.ananta.de/codecompass/':'https://new-labs.invalid/codecompass/';
const fixtures=[{"title":"Logarithmus","lab":"Logarithmus mit positiver Basis","formula":"f(x, b) = log_b(x) = ln(x)/ln(b), b ≥ 2","label":"Basis verdoppeln","before":2,"after":1},{"title":"Determinante","lab":"Determinante einer 2×2-Matrix","formula":"det([[x, 1], [1, y]]) = x·y − 1","label":"Singulären Fall finden","before":3,"after":0},{"title":"Skalarprodukt","lab":"Skalarprodukt zweier Vektoren","formula":"f(x,y) = (x,1) · (y,1) = xy + 1","label":"Orthogonalität messen","before":3,"after":0},{"title":"Euklidische Norm","lab":"Euklidische Länge","formula":"f(x, y) = ||(x,y)||₂ = √(x²+y²)","label":"Vektor skalieren","before":1.4142135623730951,"after":2.8284271247461903},{"title":"Satz des Pythagoras","lab":"Hypotenuse eines rechtwinkligen Dreiecks","formula":"c(a,b) = √(a²+b²)","label":"Eine Kathete verlängern","before":5,"after":7.211102550927978},{"title":"Varianz (Stochastik)","lab":"Varianz zweier gleich gewichteter Werte","formula":"Var(x,y) = ((x−y)²)/4","label":"Streuung aufheben","before":4,"after":0},{"title":"Wahrscheinlichkeit","lab":"Gemeinsame unabhängige Ereignisse","formula":"P(A∩B) = p·q (Unabhängigkeit)","label":"Ein Ereignis wahrscheinlicher machen","before":0.2,"after":0.32},{"title":"Bedingte Wahrscheinlichkeit","lab":"Bedingte Wahrscheinlichkeit","formula":"P(A | B) = P(A∩B)/P(B)","label":"Bedingung erweitern","before":0.4,"after":0.25},{"title":"Lineare Funktion","lab":"Lineare Funktion mit veränderlicher Steigung","formula":"f(x,m) = m·x + 1","label":"Steigung verdoppeln","before":3,"after":5},{"title":"Quadratische Funktion","lab":"Parabel mit verändertem Leitkoeffizienten","formula":"f(x,a) = a·x²","label":"Parabel nach unten öffnen","before":4,"after":-4},{"title":"Kreis","lab":"Fläche eines Kreissektors","formula":"A(r,θ) = πr²·θ/360°","label":"Radius verdoppeln","before":1.5707963267948966,"after":6.283185307179586},{"title":"Wurzel (Mathematik)","lab":"Quadratwurzel aus einer Summe","formula":"f(x,y) = √(x+y), x,y ≥ 0","label":"Radikanden vervierfachen","before":2,"after":4}];
const fmt=v=>Number(v.toFixed(3)).toString().replace('.',',');
for(const [engine,width] of [[chromium,390],[chromium,1320],[firefox,390]]){
 const browser=await engine.launch({headless:true,args:engine===chromium?['--disable-webgl','--disable-dev-shm-usage']:[]});
 try{
 const page=await browser.newPage({viewport:{width,height:820}});
 const errors=[],posts=[];page.on('pageerror',e=>errors.push(String(e)));
 await page.route('**/*',async r=>{
  const u=new URL(r.request().url());
  if(u.href===root&&live)return r.continue();
  if(u.href===root)return r.fulfill({path:html,contentType:'text/html'});
  if(u.origin===new URL(root).origin&&u.pathname.startsWith('/codecompass/wiki/current/')){
   if(live)return r.continue();
   const name=u.pathname.split('/').pop();
   if(/^(manifest|part-\d+)\.json$/.test(name))return r.fulfill({path:resolve(wikiDir,name),contentType:'application/json'});
  }
  if(u.pathname.endsWith('/auth/session'))return r.fulfill({json:{authenticated:false,roles:[],factor:5}});
  if(r.request().method()==='POST')posts.push(u.pathname);
  return r.fulfill({status:404,body:''});
 });
 await page.goto(root+'#analysis');
 if(width===390)await page.getByText('Chat →',{exact:true}).click();
 const wiki=page.locator('cc-wiki');
 await wiki.locator('summary').first().click();
 await wiki.getByRole('button',{name:'Server-Index',exact:true}).click();
 await wiki.getByText(/von 19287 Artikeln lokal geladen/).waitFor();
 const sample=width===1320&&!live?fixtures:[fixtures[0],fixtures[1],fixtures[7],fixtures[9]];
 for(const f of sample){
  await wiki.getByLabel('Wikipedia durchsuchen').fill(f.title);
  await wiki.getByRole('button',{name:'Suchen',exact:true}).click();
  const card=wiki.locator('.card').filter({has:page.getByRole('button',{name:f.title,exact:true})}).first();
  await card.waitFor();
  const revision=await card.getByRole('link',{name:/Revision/}).getAttribute('href');
  await card.getByRole('button',{name:'3D-Lernreise ↗',exact:true}).click();
  const lab=page.locator('cc-function-lab');
  await lab.getByText(f.lab,{exact:true}).waitFor();
  assert.equal(await lab.locator('.source a').getAttribute('href'),revision);
  const direction=f.after>f.before?'Steigt':f.after<f.before?'Sinkt':'Bleibt gleich';
  await lab.getByRole('button',{name:direction,exact:true}).click();
  await lab.getByRole('button',{name:f.label,exact:true}).click();
  await lab.locator('.prediction-feedback').filter({hasText:'Richtig vorhergesagt!'}).waitFor();
  await lab.locator('.comparison').filter({hasText:'Vorher: '+fmt(f.before)+' · Nachher: '+fmt(f.after)}).waitFor();
  await lab.locator('.measurement').filter({hasText:'Höhe = '+fmt(f.after)}).waitFor();
  assert.ok(await lab.locator('canvas').evaluate(el=>el.width>0&&el.height>0));
  assert.ok(await lab.evaluate(el=>el.scrollWidth<=el.clientWidth+1));
 }
 assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);
 console.log(engine.name(),width,sample.length,'real source-linked 3D math experiments, predictions, actual values PASS');
 }finally{await browser.close()}
}
