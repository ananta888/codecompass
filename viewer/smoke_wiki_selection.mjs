import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(import.meta.url);
const {chromium,firefox}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const html=resolve(process.env.VIEWER_HTML||'dist/index.html');
const wikiDir=resolve(process.env.WIKI_DIR||'wiki_data/seed');
const live=process.env.PUBLIC_TEST==='1';
const root=live?'https://webrtc.ananta.de/codecompass/':'https://wiki-fix.invalid/codecompass/';
for(const [engine,width] of [[chromium,390],[chromium,1320],[firefox,390]]){
 const browser=await engine.launch({headless:true,args:engine===chromium?['--disable-webgl','--disable-dev-shm-usage']:[]});
 try{
 const page=await browser.newPage({viewport:{width,height:820}});
 const errors=[];const calls=[];page.on('pageerror',e=>errors.push(String(e)));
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
  if(u.hostname==='api.deepseek.com'&&r.request().method()==='POST'){
   calls.push(r.request().postDataJSON().messages);return r.fulfill({json:{choices:[{message:{content:'Antwort [W1] [W3] [W5]'}}]},headers:{'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Authorization,Content-Type'}});
  }
  if(r.request().method()==='OPTIONS')return r.fulfill({status:204,headers:{'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'Authorization,Content-Type'}});
  return r.fulfill({status:404,body:''});
 });
 await page.goto(root+'#analysis');
 if(width===390)await page.getByText('Chat →',{exact:true}).click();
 const wiki=page.locator('cc-wiki');
 await wiki.locator('summary').first().click();
 await wiki.getByRole('button',{name:'Server-Index',exact:true}).click();
 await wiki.getByText(/von 19287 Artikeln lokal geladen/).waitFor();
 async function count(n,max){await wiki.locator('.selection-count').filter({hasText:new RegExp(n+' von '+max)}).waitFor()}
 async function search(title){
  await wiki.getByLabel('Wikipedia durchsuchen').fill(title);
  await wiki.getByRole('button',{name:'Suchen',exact:true}).click();
  const card=wiki.locator('.card').filter({has:page.getByRole('button',{name:title,exact:true})});
  await card.first().waitFor();
  return card.first();
 }
 async function add(title){
  const card=await search(title);
  const b=card.getByRole('button',{name:'+ In den Chat',exact:true});
  await b.click();
  await card.getByRole('button',{name:'Aus Chat entfernen',exact:true}).waitFor();
 }
 await count(0,20);
 const titles=['Analysis','Algebra','Summe','Gruppentheorie','Zeta-Funktion','Integralrechnung','Differentialrechnung','Monom','Koeffizient','Polynom','Primzahl','Menge (Mathematik)','Funktion (Mathematik)','Matrix (Mathematik)','Vektorraum','Ring (Algebra)','Körper (Algebra)','Komplexe Zahl','Reelle Zahl','Natürliche Zahl'];
 const n=width===1320&&!live?20:8;
 for(const [i,t] of titles.slice(0,n).entries()){await add(t);await count(i+1,20)}
 const extra=await search('Lineare Algebra');
 assert.equal(await extra.getByRole('button',{name:'+ In den Chat',exact:true}).isEnabled(),n<20);
 await wiki.getByRole('button',{name:'Analysis ×',exact:true}).click();await count(n-1,20);
 await add('Lineare Algebra');await count(n,20);
 const sum=await search('Summe');await sum.getByRole('button',{name:'3D-Lernreise ↗',exact:true}).click();
 const lab=page.locator('cc-function-lab');await lab.getByText('f(x, y) = x + y',{exact:true}).waitFor();
 await lab.locator('.measurement').filter({hasText:'Höhe = 3'}).waitFor();
 const revision=await sum.getByRole('link',{name:/Revision/}).getAttribute('href');
 assert.equal(await lab.locator('.source a').getAttribute('href'),revision);
 const integral=await search('Integralrechnung');
 await integral.getByRole('button',{name:'3D-Lernreise ↗',exact:true}).click();
 await lab.getByText('Orientiertes Integral',{exact:true}).waitFor();
 await lab.getByRole('button',{name:'Sinkt',exact:true}).click();
 await lab.getByText('Vermutung gespeichert – miss jetzt den zweiten Punkt.').waitFor();
 await lab.getByRole('button',{name:'Grenzen vertauschen',exact:true}).click();
 await lab.locator('.prediction-feedback').filter({hasText:'Richtig vorhergesagt! Gemessene Änderung: -4'}).waitFor();
 await lab.locator('.comparison').filter({hasText:'Vorher: 2 · Nachher: -2'}).waitFor();
 await lab.locator('.measurement').filter({hasText:'Höhe = -2'}).waitFor();
 await count(n,20);
 await (await search('Summe')).getByRole('button',{name:'3D-Lernreise ↗',exact:true}).click();
 await lab.getByText('f(x, y) = x + y',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Infinity',exact:true}).click();
 await lab.getByText('Infinity · 3D-Lernreise',{exact:true}).waitFor();
 await page.getByLabel('Lernprofil',{exact:true}).click();
 await page.getByLabel('Erklärniveau',{exact:true}).selectOption('4');
 await page.getByLabel('Fertig',{exact:true}).click();
 await lab.getByText('Infinity · Messauftrag, Lernstufe 5',{exact:true}).waitFor();
 await lab.getByRole('button',{name:'0',exact:true}).click();
 await lab.getByRole('button',{name:'x + 1 ausprobieren',exact:true}).click();
 await lab.locator('.prediction-feedback').filter({hasText:'Vergleiche deine Vermutung'}).waitFor();
 await lab.getByRole('button',{name:'Beispiel zurücksetzen',exact:true}).click();
 await lab.getByRole('button',{name:'1',exact:true}).click();
 await lab.getByRole('button',{name:'x + 1 ausprobieren',exact:true}).click();
 await lab.locator('.prediction-feedback').filter({hasText:'Richtig vorhergesagt! Gemessene Änderung: 1'}).waitFor();
 await lab.locator('.measurement').filter({hasText:'Höhe = 4'}).waitFor();
 await lab.getByRole('button',{name:'3 · Kurztest',exact:true}).click();
 await lab.getByRole('button',{name:'Sie wächst um 1.',exact:true}).click();
 await lab.getByRole('status').filter({hasText:'Richtig!'}).waitFor();
 const canvas=lab.locator('canvas');assert.ok(await canvas.evaluate(el=>el.width>0&&el.height>0));

 await page.getByLabel('KI-Einstellungen öffnen').click();
 await page.getByRole('button',{name:'Eigene Schlüssel',exact:true}).click();
 await page.getByLabel('Anbieter',{exact:true}).selectOption('DeepSeek');
 if(!(await page.getByLabel('API-Schlüssel',{exact:true}).count()))await page.getByRole('button',{name:'Eigener API-Schlüssel',exact:true}).click();
 await page.getByLabel('API-Schlüssel',{exact:true}).fill('sk-fake-wiki-selection');
 await page.getByText('Für diesen Tab übernehmen',{exact:true}).click();
 await page.getByLabel('KI-Einstellungen schließen').click();
 await page.getByLabel('Frage',{exact:true}).fill('Erkläre die Summe');
 await page.getByRole('button',{name:/fragen · 1 Anfrage/}).click();
 await page.locator('cc-chat [role=status]').filter({hasText:'Fertig'}).waitFor();
 assert.equal(calls.length,1);
 const evidence=JSON.parse(calls[0][1].content).Beleg;
 for(let i=1;i<=n;i++)assert.match(evidence,new RegExp('\\[W'+i+'\\]'));
 assert.match(evidence,/Wikipedia · Summe/);
 assert.match(JSON.parse(calls[0][1].content).Simulation,/Höhe=4/);
 await page.getByLabel('KI-Einstellungen öffnen').click();
 await page.getByRole('button',{name:'Browser-Qwen · lokal',exact:true}).click();
 await page.getByLabel('KI-Einstellungen schließen').click();
 await count(n,2);
 assert.match(await wiki.locator('.selection-count').innerText(),/reduzieren/);
 await wiki.getByRole('button',{name:'Alle Wiki-Belege entfernen',exact:true}).click();
 await count(0,2);
 await add('Summe');await count(1,2);
 await add('Analysis');await count(2,2);
 const third=await search('Algebra');assert.equal(await third.getByRole('button',{name:'+ In den Chat',exact:true}).isEnabled(),false);
 assert.deepEqual(errors,[]);
 console.log(engine.name(),width,'real wiki data: extended API references, interactive Summe 3D measurement/quiz and payload, limits PASS');
 }finally{await browser.close()}
}
