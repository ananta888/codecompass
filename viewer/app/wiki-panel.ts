import type {LabSource} from './function-demos';
import {Component,computed,input,signal,output} from '@angular/core';
import {binary,hash} from './runner';
import {Article,Hit,WikiIndex,rankTitles} from './math-wiki';

type Manifest={version:number,shards:{file:string,sha256:string,count:number,offset?:number,compressed?:number,bytes?:number}[],titles?:Record<string,number>,count:number};
const limitBytes=48*1024*1024;
function checkManifest(m:Manifest){
 if(m?.version!==1||!Array.isArray(m.shards)||!m.shards.length||!Number.isSafeInteger(m.count)||
  (m.titles!==undefined&&(!m.titles||typeof m.titles!=='object'||Array.isArray(m.titles)||
   Object.values(m.titles).some(i=>!Number.isSafeInteger(i)||!m.shards[i])))||
  !m.shards.every(s=>typeof s?.file==='string'&&/^[a-zA-Z0-9_-]+\.json$/.test(s.file)&&/^[0-9a-f]{64}$/.test(s.sha256)&&Number.isSafeInteger(s.count)))
  throw Error('Manifest ungültig.');
 return m
}
async function validated(blob:Blob,item:Manifest['shards'][number]){
 if(blob.size>limitBytes||await hash(blob)!==item.sha256)throw Error('Prüfsumme oder Größe falsch. Bitte Paket prüfen.');
 const pack=JSON.parse(await blob.text());
 if(pack?.articles?.length!==item.count)throw Error('Anzahl der Artikel stimmt nicht.');
 return pack
}
@Component({selector:'cc-wiki',standalone:true,template:`
<details>
<summary>Wikipedia · Mathematik <b>{{manifest?.count??index().articles.size}} Artikel</b></summary>
<div class="wp">
<small>Hintergrundwissen zum ausgewählten Thema. Ein Artikel kann einen Begriff erklären, aber keinen Lean-Schritt bestätigen.</small>
<div class="controls">
<label class="file">Dump öffnen<input type="file" aria-label="Wikipedia-Dump" accept=".ccwiki" [disabled]="loading()||busy()" (change)="openDump($any($event.target))"></label>
<label class="file">Paket öffnen<input type="file" aria-label="Wikipedia-Paket" multiple accept=".json" [disabled]="loading()||busy()" (change)="files($any($event.target))"></label>
@if(embedded){<button [disabled]="loading()||busy()" (click)="restore()">Startpaket</button>}
@if(hosted){<button [disabled]="loading()||busy()" (click)="server()">Server-Index</button>}
</div>
<small>Eine .ccwiki-Datei bleibt auf diesem Gerät. Nur passende Teile werden eingelesen. Für einzelne JSON-Dateien gilt die Grenze von 48 MiB. Mit manifest.json prüfen wir die gewählten Teile. Der Server-Index lädt bei der Suche passende Teile nach.</small>
@if(note()){<small aria-live="polite">{{note()}}</small>}
@if(index().articles.size||manifest){
<div class="controls"><input type="search" aria-label="Wikipedia durchsuchen" [value]="query()" (input)="setQuery($any($event.target).value)" placeholder="Begriff oder Frage" (keydown.enter)="lookup()">
<button [disabled]="loading()||busy()" (click)="lookup()">Suchen</button></div>
<label class="auto"><input type="checkbox" aria-label="Wikipedia automatisch nutzen" [checked]="auto()" [disabled]="busy()" (change)="auto.set($any($event.target).checked)"> Besten lokalen Treffer automatisch mitgeben</label>
<small>Die Suche nutzt das Thema und deine Frage oder den eingegebenen Suchbegriff. Manuelle Auswahl hat Vorrang. Bei externem Chat gehen ausgewählte Auszüge an den Anbieter. Bei vielen Quellen werden die Auszüge kürzer; alle ausgewählten Quellen bleiben zitierbar.</small>
<small class="selection-count" aria-live="polite">{{selected().length}} von {{maxSelected()}} Wikipedia-Belegen ausgewählt.
@if(selected().length>=maxSelected()){ Entferne oben einen Beleg, um einen anderen hinzuzufügen. }
@if(selected().length>maxSelected()){ Vor dem Browser-Chat bitte auf {{maxSelected()}} Belege reduzieren. }
@if(busy()){ Auswahl pausiert während der Anfrage. }
</small>
@if(selected().length){<button class="clear-wiki" [disabled]="busy()" (click)="clearSelection()">Alle Wiki-Belege entfernen</button>}
@for(h of selected();track h.article.title){
<button class="chip" (click)="remove(h)" [disabled]="busy()">{{h.article.title}} ×</button>}
@if(!results().length){<p>Kein passender Eintrag. Versuche einen mathematischen Begriff.</p>}
@for(h of results();track h.article.title){
<div class="card">
<button class="title" (click)="explore(h.article.title)">{{h.article.title}}</button>
@if(h.via){<small>Verknüpft mit {{h.via}}</small>}
<small>{{h.section.heading}}</small>
<button class="edge" [disabled]="busy()" (click)="openLab(h)">3D-Lernreise ↗</button>
<div>{{h.section.text.slice(0,320)}}{{h.section.text.length>320?' …':''}}</div>
<small><a target="_blank" rel="noopener noreferrer" [href]="h.article.url">Revision {{h.article.revision}} ↗</a>
 · {{h.article.attribution}} · <a target="_blank" rel="noopener noreferrer" href="https://creativecommons.org/licenses/by-sa/4.0/">{{h.article.license}}</a></small>
<button [disabled]="busy()||(!chosen(h)&&selected().length>=maxSelected())" [attr.aria-pressed]="chosen(h)" (click)="pin(h)">{{chosen(h)?'Aus Chat entfernen':'+ In den Chat'}}</button>
@if(neighbors(h.article).length){
<details><summary>Artikelnetz · {{neighbors(h.article).length}} Nachbarn</summary>
@for(title of neighbors(h.article).slice(0,show());track title){
<button class="edge" [disabled]="loading()||busy()" (click)="explore(title)">{{h.article.links.includes(title)?'→':'←'}} {{title}}</button>}
@if(neighbors(h.article).length>show()){<button (click)="show.update(more)">Mehr Verweise</button>}
</details>}
</div>}
}
</div></details>
`,styles:[`
:host{display:block;color:#193954;overflow-wrap:anywhere;margin:9px 0}
summary{display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;background:#fef0c8;padding:10px;border-radius:12px;cursor:pointer;font-weight:650}
summary:before{content:'▸'}details[open]>summary:before{content:'▾'}summary b{font-size:13px;font-weight:500}
.wp{border:1px solid #eadcb8;border-radius:12px;padding:9px;background:#fffcf4}
small{display:block;font-size:14px;color:#425870;margin:6px 0;line-height:1.45}
.controls{display:flex;gap:5px;flex-wrap:wrap;margin:8px 0}.auto{display:block;font-size:15px}
button,input,.file{max-width:100%;font:inherit;font-size:15px;min-height:40px;padding:7px;border-radius:9px;border:1px solid #cdd9e4}
button,.file{cursor:pointer;background:#eef9f8;color:#08544b;overflow-wrap:anywhere;margin-bottom:3px}
button:disabled{opacity:.55}.file{position:relative;display:grid;align-items:center;box-sizing:border-box}
.file input{position:absolute;inset:0;opacity:0;width:100%;box-sizing:border-box;cursor:pointer}.file:focus-within{outline:2px solid teal}
input[type=search]{min-width:100px;flex:1}
input[type=checkbox]{min-height:0;accent-color:#11635b}
.card{margin-top:10px;background:white;border-radius:12px;padding:9px;border:1px solid #e5e9ec;font-size:15px;line-height:1.45}
.card summary{background:#edf3fa;font-size:14px}
.title{font-size:17px;font-weight:bold;background:none;border:0;text-align:left;padding:0;color:#13436a}
.chip,button[aria-pressed=true]{background:#10655e;color:white}
.edge{font-size:14px;margin:4px 4px 0 0}
`]})
export class WikiPanel{
 topic=input('');context=input('');question=input('');busy=input(false);maxSelected=input(2);explainGraph=output<LabSource>();
 index=signal(new WikiIndex([]));
 note=signal('');loading=signal(false);
 auto=signal(false);
 show=signal(6);more=(n:number)=>n+6;
 embedded=!!document.getElementById('mathwiki')?.textContent?.trim();
 hosted=/^https?:$/.test(location.protocol);
 manifest?:Manifest;
 private archive?:{file:File,start:number};
 private pages=new Map<number,{pack:unknown,bytes:number}>();
 private search=signal({topic:'',text:''});
 private pinned=signal<{topic:string,hits:Hit[]}>({topic:'',hits:[]});
 query=computed(()=>this.search().topic===this.topic()?this.search().text:'');
 results=computed(()=>{
  const index=this.index(),query=this.query().trim();
  const hits=index.search(query||this.question(),this.context(),5);
  const exact=index.articles.get(query);
  if(!exact)return hits;
  const primary=hits.find(h=>h.article===exact)??{article:exact,section:exact.sections[0],via:'',score:0};
  return [primary,...hits.filter(h=>h.article!==exact).slice(0,4)]
 });
 selected=computed(()=>{
  const manual=this.pinned().topic===this.topic()?this.pinned().hits:[];
  return manual.length||!this.auto()?manual:this.results().slice(0,1)
 });
 constructor(){if(this.embedded)void this.restore()}
 setQuery(text:string){this.search.set({topic:this.topic(),text})}
 openLab(h:Hit){this.explainGraph.emit({title:h.article.title,revision:h.article.revision,url:h.article.url,heading:h.section.heading,via:h.via})}
 chosen(h:Hit){return this.selected().some(x=>x.article.title===h.article.title)}
 clearSelection(){if(!this.busy()){this.auto.set(false);this.pinned.set({topic:this.topic(),hits:[]})}}
 remove(h:Hit){
  if(this.busy())return;
  const hits=this.selected().filter(x=>x.article.title!==h.article.title);
  if(!hits.length)this.auto.set(false);
  this.pinned.set({topic:this.topic(),hits})
 }
 pin(h:Hit){
  if(this.chosen(h)){this.remove(h);return}
  if(!this.busy()&&this.selected().length<this.maxSelected())this.pinned.set({topic:this.topic(),hits:[...this.selected(),h]})
 }
 neighbors(a:Article){
  const titles=this.manifest?.titles;
  return this.index().neighbors(a).filter(t=>this.index().articles.has(t)||!!titles&&Object.hasOwn(titles,t))
 }
 private install(data:unknown[],m?:Manifest){
  const idx=new WikiIndex(data);
  if(!idx.articles.size&&!m)throw Error('Keine Artikel gefunden.');
  this.manifest=m;this.archive=undefined;this.pages.clear();this.index.set(idx);this.auto.set(false);this.pinned.set({topic:'',hits:[]});
  this.setQuery('');this.show.set(6)
 }
 private async run(fn:()=>Promise<void>){
  if(this.loading())return;
  this.loading.set(true);this.note.set('Lade Wikipedia …');
  try{await fn();this.note.set(this.manifest?this.index().articles.size+' von '+this.manifest.count+' Artikeln lokal geladen.':'Paket bereit.')}
  catch(e){this.note.set(e instanceof Error&&e.constructor===Error?e.message:'Wikipedia-Paket konnte nicht geladen werden.')}
  finally{this.loading.set(false)}
 }
 restore(){return this.run(async()=>this.install([JSON.parse(await (await binary('mathwiki')).text())]))}
 files(el:HTMLInputElement){
  const files=Array.from(el.files||[]);el.value='';
  if(!files.length)return;
  return this.run(async()=>{
   if(files.reduce((s,f)=>s+f.size,0)>limitBytes)throw Error('Bitte kleinere Paketteile wählen.');
   const info=files.find(f=>f.name==='manifest.json');
   const m=info?checkManifest(JSON.parse(await info.text())):undefined;
   const data=[];
   for(const f of files)if(f!==info){
    const item=m?.shards.find(s=>s.file===f.name);
    if(m&&!item)throw Error('Datei fehlt im Manifest.');
    data.push(item?await validated(f,item):JSON.parse(await f.text()))
   }
   this.install(data)
  })
 }
 async openDump(input:HTMLInputElement){
  const file=input.files?.[0];input.value='';if(!file)return;
  await this.run(async()=>{
   const head=await file.slice(0,12).arrayBuffer();
   if(head.byteLength!==12||new TextDecoder().decode(head.slice(0,8))!=='CCWIKI1\n')throw Error('Keine gültige .ccwiki-Datei.');
   const start=12+new DataView(head).getUint32(8,true);
   if(start-12>limitBytes||start>=file.size)throw Error('Ungültiger Index.');
   const m=checkManifest(JSON.parse(await file.slice(12,start).text()));
   let cursor=0,count=0;
   for(const shard of m.shards){
    if(shard.offset!==cursor||![shard.bytes,shard.compressed,shard.count].every(v=>Number.isSafeInteger(v)&&v!>0&&v!<=limitBytes))throw Error('Ungültiger Paketteil.');
    count+=shard.count;cursor+=shard.compressed!
   }
   if(start+cursor!==file.size||count!==m.count||Object.keys(m.titles??{}).length!==count)throw Error('Unvollständiger Dump.');
   const archive={file,start},part=m.shards[0],blob=await this.readArchive(archive,part);
   const pack=await validated(blob,part);
   this.install([pack],m);this.archive=archive;this.pages.set(0,{pack,bytes:blob.size})
  })
 }
 private async readArchive(archive:{file:File,start:number},part:Manifest['shards'][number]){
  const offset=archive.start+part.offset!;
  const reader=archive.file.slice(offset,offset+part.compressed!).stream().pipeThrough(new DecompressionStream('gzip')).getReader();
  const pieces:BlobPart[]=[];let total=0;
  try{
   for(;;){
    const chunk=await reader.read();if(chunk.done)break;
    total+=chunk.value.byteLength;if(total>part.bytes!)throw Error('Fehlerhafte Paketgröße.');
    pieces.push(new Uint8Array(chunk.value))
   }
  }finally{await reader.cancel()}
  if(total!==part.bytes)throw Error('Unvollständige Daten.');
  return new Blob(pieces)
 }
 private async fetchPart(path:string){
  const r=await fetch('./wiki/current/'+path,{mode:'same-origin',redirect:'error',credentials:'same-origin',signal:AbortSignal.timeout(20000)});
  if(!r.ok||Number(r.headers.get('content-length'))>limitBytes)throw Error('Kein passender Server-Index verfügbar.');
  const blob=await r.blob();
  if(blob.size>limitBytes)throw Error('Paket zu groß.');
  return blob
 }
 async server(){
  await this.run(async()=>{
   const m=checkManifest(JSON.parse(await (await this.fetchPart('manifest.json')).text()));
   const part=m.shards[0],blob=await this.fetchPart(part.file);
   const pack=await validated(blob,part);
   this.install([pack],m);
   this.pages.set(0,{pack,bytes:blob.size})
  })
 }
 private async loadTitles(matches:string[]){
  const m=this.manifest;
  if(!m)return;
  const ids=new Set(matches.map(t=>m.titles?.[t]).filter((i):i is number=>Number.isSafeInteger(i)&&!!m.shards[i!]));
  if(!ids.size)ids.add(0);
  const next=new Map(this.pages);
  for(const id of [...ids].slice(0,3).reverse()){
   const cached=next.get(id);next.delete(id);
   if(cached)next.set(id,cached);
   else{
    const part=m.shards[id],blob=this.archive?await this.readArchive(this.archive,part):await this.fetchPart(part.file);
    next.set(id,{pack:await validated(blob,part),bytes:blob.size})
   }
   while(next.size>1&&(next.size>6||[...next.values()].reduce((s,v)=>s+v.bytes,0)>12*1024*1024))next.delete(next.keys().next().value!)
  }
  this.index.set(new WikiIndex([...next.values()].map(v=>v.pack)));this.pages=next
 }
 lookup(){
  this.show.set(6);
  if(this.manifest){
   const q=this.query().trim()||this.question();
   return this.run(()=>this.loadTitles([q,...rankTitles(Object.keys(this.manifest?.titles||{}),q,this.context())]))
  }
 }
 async explore(title:string){
  this.setQuery(title);this.show.set(6);
  if(!this.index().articles.has(title)&&this.manifest)await this.run(()=>this.loadTitles([title]))
 }
}
