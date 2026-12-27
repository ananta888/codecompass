import {build} from 'esbuild';
import fs from 'node:fs';
import {gzipSync} from 'node:zlib';
// Run from viewer/ and keep this benchmark independent from WebGL initialization.
const code=await build({entryPoints:['wiki_eval/browser.ts'],bundle:true,write:false,minify:true,plugins:[{name:'worker',setup(b){
 b.onLoad({filter:/wllama\/esm\/index\.js$/},args=>{
 const raw=fs.readFileSync(args.path,'utf8');
 if(!raw.includes('new Worker(workerURL, { type: "module" })'))throw Error('check worker version');
 return {contents:raw.replace('new Worker(workerURL, { type: "module" })',"new Worker(workerURL)")};
 });
}}]});
const wasm=gzipSync(fs.readFileSync('node_modules/@wllama/wllama/esm/wasm/wllama.wasm')).toString('base64');
const hits=JSON.parse(fs.readFileSync('wiki_eval/hits.json'));
const cases=JSON.parse(fs.readFileSync('wiki_eval/cases.json'));
const roles=['Ananta','Infinity','Luna'];
const prompts=[1,12,9].map((id,i)=>{
 const c=cases.find(x=>x.i===id);
 const q=['Welcher Beweisterm genügt hier?', 'Wie wird die Summe abgeschätzt?', 'Welche Ausnahme muss man bei der Spiegelung beachten?'][i];
 return {id,role:roles[i],system:'Du bist '+roles[i]+'. Antworte in einem deutschen Satz mit Beleg. Wikipedia ist nur Hintergrund.',
 user:c.context.slice(0,240)+'\n'+hits[id].text.slice(0,160)+'\n'+q};
});
fs.mkdirSync('dist',{recursive:true});
fs.writeFileSync('dist/benchmark.html',`<!doctype html><meta charset="utf-8"><title>CodeCompass · Modellvergleich</title>
<style>body{font:18px system-ui;max-width:48rem;margin:auto;padding:2rem;color:#20384b}input,button,select{font:inherit;margin:6px;padding:8px;max-width:95%}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>
<h1>Lean · Drei Kurzfragen</h1>
<p>Qwen läuft im Browser. Für einen Adapter die entpackte GGUF-Datei der passenden Rolle wählen. Ohne Adapter laufen die drei Fragen nacheinander.</p>
<label>Qwen <input id="model" type=file></label><br><label>LoRA <input id="adapter" type=file></label><br>
<select id="provider"><option>Qwen</option><option>DeepSeek</option><option>OpenRouter</option></select>
<p>Externe Anbieter benötigen eine angemeldete CodeCompass-Sitzung und können Kosten verursachen. Pro Start bis zu drei Anfragen mit den unten aufgeführten öffentlichen Belegen. Das Gateway muss das Budget begrenzen.</p>
<button id="go">Vergleich starten</button><pre id="result"></pre><details><summary>Testfragen</summary><pre id="data">${JSON.stringify(prompts,null,2).replaceAll('<','&lt;').replaceAll(' & ',' &amp; ')}</pre></details>
<script id="wasm" type="application/octet-stream">${wasm}</script><script>${code.outputFiles[0].text.replaceAll('</script','<\\/script')}</script>`);
