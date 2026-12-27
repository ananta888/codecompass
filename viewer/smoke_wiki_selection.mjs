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
 await count(0,5);
 for(const [i,t] of ['Analysis','Algebra','Summe','Gruppentheorie','Zeta-Funktion'].entries()){
  await add(t);await count(i+1,5);
 }
 const sixth=await search('Integralrechnung');assert.equal(await sixth.getByRole('button',{name:'+ In den Chat',exact:true}).isEnabled(),false);
 await wiki.getByRole('button',{name:'Analysis ×',exact:true}).click();await count(4,5);
 await add('Integralrechnung');await count(5,5);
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
 for(let n=1;n<=5;n++)assert.match(evidence,new RegExp('\\[W'+n+'\\]'));
 assert.match(evidence,/Wikipedia · Summe/);
 await page.getByLabel('KI-Einstellungen öffnen').click();
 await page.getByRole('button',{name:'Browser-Qwen · lokal',exact:true}).click();
 await page.getByLabel('KI-Einstellungen schließen').click();
 await count(5,2);
 assert.match(await wiki.locator('.selection-count').innerText(),/reduzieren/);
 await wiki.getByRole('button',{name:'Alle Wiki-Belege entfernen',exact:true}).click();
 await count(0,2);
 await add('Summe');await count(1,2);
 await add('Analysis');await count(2,2);
 const third=await search('Algebra');assert.equal(await third.getByRole('button',{name:'+ In den Chat',exact:true}).isEnabled(),false);
 assert.deepEqual(errors,[]);
 console.log(engine.name(),width,'real wiki data: 5 API references including Summe, payload, explicit limit, reset, browser limit PASS');
 }finally{await browser.close()}
}
