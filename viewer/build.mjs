import {createHash} from 'node:crypto';
import {gzipSync} from "node:zlib";
import {build} from 'esbuild';
import {transformAsync} from '@babel/core';
import angularLinker from '@angular/compiler-cli/linker/babel';
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
execFileSync(process.execPath,['node_modules/@angular/compiler-cli/bundles/src/bin/ngc.js','-p','tsconfig.json'],{stdio:'inherit'});
// Blob module workers fail on opaque file origins. The pinned CPU build is classic-worker compatible.
const localWorker={name:'offline-worker',setup(b){
 // three-forcegraph 1.44.7 calls resetCountdown on the state instead of the engine.
 b.onLoad({filter:/three-forcegraph\.mjs$/},args=>{
   const code=fs.readFileSync(args.path,'utf8');
   if(!code.includes('state.resetCountdown();'))throw Error('Recheck reheat behavior');
   return {contents:code.replace('state.resetCountdown();','state.engine.resetCountdown(); state.engine.run();')};
 });
 // Forward two batch-rendering options declared by the types and the underlying Three graph.
 b.onLoad({filter:/3d-force-graph\.mjs$/},args=>{
   const code=fs.readFileSync(args.path,'utf8');
   if(!code.includes("'jsonUrl', 'graphData'"))throw Error('Recheck graph wrapper');
   return {contents:code.replace("'jsonUrl', 'graphData'","'optimizeNodeRendering', 'optimizeLinkRendering', 'jsonUrl', 'graphData'")};
 });
 b.onLoad({filter:/wllama\/esm\/index\.js$/},args=>{
   const code=fs.readFileSync(args.path,'utf8');
   const key='new Worker(workerURL, { type: "module" })';
   if(!code.includes(key))throw Error('Recheck worker API');
   return {contents:code.replace(key,'new Worker(workerURL)')};
 });
}};
const linkAngular={name:'angular-aot-linker',setup(b){
 b.onLoad({filter:/node_modules\/@angular\/.*\.m?js$/},async args=>{
  const code=fs.readFileSync(args.path,'utf8');
  if(!code.includes('ɵɵngDeclare'))return;
  const result=await transformAsync(code,{filename:args.path,plugins:[angularLinker],configFile:false,babelrc:false,sourceMaps:false});
  return {contents:result.code,loader:'js'};
 });
}};
const {outputFiles}=await build({entryPoints:['.build/main.js'],plugins:[localWorker,linkAngular],bundle:true,minify:true,write:false,legalComments:'inline',define:{ngDevMode:'false'},target:'es2022'});
const code=outputFiles[0].text.replace(/<\/script/gi,'<\\/script');
const input=JSON.parse(fs.readFileSync(process.argv[2]||'example.json','utf8'));
const packages=JSON.parse(fs.readFileSync('package-lock.json','utf8')).packages;
const licenses=new Set(['Ananta-Trio · ananta888/ananta · frontend-angular/src/assets/ananta-trio · a4c8b17 · AGPL-3.0']);
input.trio=['Ananta','Infinity','Luna'].map(name=>'data:image/webp;base64,'+fs.readFileSync(name+'.webp').toString('base64'));
for(const [dir,info] of Object.entries(packages)){
 if(!dir||info.dev||!fs.existsSync(dir))continue;
 for(const f of fs.readdirSync(dir).filter(n=>/^licen[cs]e(\.txt|\.md)?$/i.test(n))){
  licenses.add(fs.readFileSync(dir+'/'+f,'utf8'));
 }
}
if(fs.existsSync('../docs/lean-qwen-overlays.zip')){
 const bundle=JSON.parse(execFileSync(process.env.PYTHON||'python3',['catalog.py'],{maxBuffer:8000000}));
 input.qwenCatalog=bundle.keys;
 licenses.add(bundle.notices);
}
// Small, versioned CC BY-SA seed, independent of the project payload.
const seed=fs.readFileSync('wiki_data/seed/part-00000.json');
const manifest=JSON.parse(fs.readFileSync('wiki_data/seed/manifest.json','utf8'));
if(manifest.shards.length!==1||createHash('sha256').update(seed).digest('hex')!==manifest.shards[0].sha256)throw Error('Check Wikipedia seed hash');
licenses.add('Wikipedia (de) · '+manifest.snapshot+' · '+manifest.license+' · '+manifest.licenseUrl+' · gekürzt und aufbereitet. Autorenschaft und Versionslinks je Artikel im Wikipedia-Bereich.');
input.qwenCatalog??={};
for(const size of ['','mini-'])for(const name of ['ananta','infinity','luna']){
 const id='wiki-'+size+name+'.gguf';
 input.qwenCatalog[id]='gzip:'+fs.readFileSync('wiki_train/'+id+'.gz').toString('base64')
}
input.notice=[input.notice||'',...licenses].join('\n');
const speech=await build({entryPoints:['speech-worker.js'],bundle:true,write:false,platform:'browser',minify:false});
input.notice+='\nmeSpeak 2.0.2 · Norbert Landsteiner · GNU GPL · https://registry.npmjs.org/mespeak/-/mespeak-2.0.2.tgz';
const data=JSON.stringify(input).replaceAll('<','\\u003c');
fs.mkdirSync('dist',{recursive:true});
fs.writeFileSync('dist/index.html',fs.readFileSync('index.html','utf8').replace('<script type="application/octet-stream" id="payload">',()=>'<script type="application/octet-stream" id="mathwiki">'+gzipSync(seed).toString('base64')+'</script><script type="application/octet-stream" id="payload">').replace('WASM_HERE',()=>gzipSync(fs.readFileSync('node_modules/@wllama/wllama/esm/wasm/wllama.wasm')).toString('base64'))
.replace('VOICE_HERE',()=>gzipSync(speech.outputFiles[0].contents).toString('base64'))
.replace('LORA_HERE',()=>process.argv[3]?gzipSync(fs.readFileSync(process.argv[3])).toString('base64'):'')
.replace('LABEL_HERE',()=>process.argv[3]?'CodeCompass · '+(process.argv[4]||'lokal').replace(/[^a-zA-Z0-9 .-]/g,''):'')
.replace('DATA_HERE',()=>gzipSync(data).toString('base64')).replace('SCRIPT_HERE',()=>code));

