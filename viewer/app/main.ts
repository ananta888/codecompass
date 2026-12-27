import '@angular/compiler';
import {Chat} from './chat';
import {HostListener,Component,ViewChild,signal,provideZonelessChangeDetection,ChangeDetectorRef,inject} from '@angular/core';
import {bootstrapApplication} from '@angular/platform-browser';
import {GraphViewerComponent} from './graph-viewer.component';
import {Atlas,normalize,Graph,Node} from './atlas';
import {Surface} from './surface';

const start='lean:Main.lean:6::riemannZeta_eq_zero_re';
@Component({selector:'cc-map',host:{'[class.expanded]':'maximized','[class.zetaOnly]':"mode==='zeta'",'[class.blend]':"mode==='overlay'",'[class.rotateZ]':"target==='zeta'"}, standalone:true,imports:[GraphViewerComponent,Surface,Chat],template:`
<div class="switcher">
<div role="group" aria-label="Ansicht wechseln" class="tabs">
@for(tab of modes;track tab.id){
<button [attr.aria-pressed]="mode===tab.id" (click)="showMode(tab.id)">{{tab.name}}</button>
}
</div>
<button class="expand" [attr.aria-pressed]="maximized" (click)="zoomView()">{{maximized?'⤢ Zurück':'⛶ Vollbild'}}</button>
@if(mode==='overlay'){
<div class="mix"><span>Drehen</span>
<button (click)="target='graph'" [attr.aria-pressed]="target==='graph'">Karte</button>
<button (click)="target='zeta'" [attr.aria-pressed]="target==='zeta'">ζ</button>
<label>ζ <input aria-label="Deckkraft Zeta" type="range" min="15" max="90" [value]="opacity" (input)="opacity=+$any($event.target).value"> {{opacity}}%</label>
<button (click)="measure=!measure" [attr.aria-pressed]="measure">Messen</button>
</div>}
</div>
<header><strong><i>⌘</i> CodeCompass</strong><span>{{atlas.raw.source_ref}} · {{atlas.raw.nodes.length}} Knoten · {{atlas.raw.edges.length}} Kanten</span>
<button (click)="input.click()">JSON öffnen</button><input hidden type="file" #input (change)="read(input)" accept=".json">

@if(atlas.nodes.has(start)){<button (click)="go(start)">Zum Hauptsatz</button>}
<button (click)="toggleChat()" [attr.aria-pressed]="chat">Agenten-Chat</button><button (click)="info.showModal()">Hilfe</button></header>
<dialog #info><button (click)="info.close()">Schließen</button><h2>Projektkarte</h2>
<p>Ziehen dreht die Karte. Mit dem Mausrad oder zwei Fingern zoomst du. Wähle eine Domäne und dann einen Knoten. Die Pfeile zeigen die Richtung der Beziehung.</p>
<p>Die Suche oben durchläuft alle Ebenen. Die Filter darunter wirken auf den aktuellen Ausschnitt. Die Zeta-Fläche lässt sich unabhängig drehen und abtasten. Ihre Achsen haben keine räumliche Entsprechung im Codegraphen.</p>
<p>Overlay legt die Ansichten optisch übereinander. Wähle die drehbare Ebene und regle die Deckkraft von ζ. Knoten sind keine Messpunkte. „Messen“ öffnet die Werte der Zeta-Fläche.</p>
<p>Die Verweise wurden statisch ermittelt. Die deutsche Erklärung ist eine KI-Lernhilfe. Weder Verweise noch Grafik ersetzen eine formale Prüfung. JSON-Dateien werden im Browser verarbeitet.</p>
<a href="https://github.com/ananta888/codecompass/tree/main/viewer" target="_blank" rel="noopener">Quellcode · AGPL-3.0-or-later · Peter Stuiber</a>
<pre>{{atlas.raw.notice}}</pre></dialog>
@if(error()){<p role="alert">{{error()}}</p>}
<nav>
<button (click)="back()" [disabled]="!history.length">← Zurück</button>
<button (click)="show('domains')">Domänen</button><select aria-label="Domäne wählen" (change)="choose($any($event.target))"><option value="">Gebiet wählen</option>
@for(d of atlas.domains.keys();track d){<option [value]="d">{{d}}</option>}</select>
<button (click)="show('files')">Dateien</button>
<button (click)="show('lessons')" [hidden]="!lessons">Alle {{lessons}} Sätze</button>
<button (click)="show('all')">Gesamtgraph</button>
<div class="lookup"><input placeholder="Projektweit suchen …" aria-label="Projektweit suchen" #query (input)="find(query.value)" (keydown.escape)="matches=[]" (keydown.enter)="matches.length&&go(matches[0].node_id)">
@if(matches.length){<div class="hits">@for(n of matches; track n.node_id){<button (click)="go(n.node_id)">{{n.attributes['name']}} · {{n.attributes['domain_id']}}</button>}</div>}</div>
<span>{{caption}}</span></nav>
<div class="layers">
@if(tour.length){<button class="sun" (click)="step(0)">Geführter Weg</button>}
@if(current[0]==='tour'){<button (click)="step(+current[1]-1)" [disabled]="current[1]==='0'">‹</button>
<b>{{+current[1]+1}} / {{tour.length}} · {{questions[+current[1]]}}</b>
<button (click)="step(+current[1]+1)" [disabled]="+current[1]===tour.length-1">Weiter ›</button>}
<label><input type="checkbox" checked (change)="toggle('references')">╌╌▶ Verweise</label>
<label><input type="checkbox" checked (change)="toggle('contains')">━━▶ Enthält</label>
<label><input type="checkbox" checked (change)="toggle('imports')">Importe</label>
<label><input type="checkbox" checked (change)="labels=!labels">Texte in 3D</label>
</div>
<main [class.hideLabels]="!labels"><article>
<app-graph-viewer #viewer [rawGraphData]="view" [chatOpen]="chat">
<div class="projection" [style.--alpha]="opacity/100">
@if(visited){<zeta-layer id="zeta" [compact]="mode==='overlay'||maximized" [controls]="mode==='overlay'?measure:!maximized||showValues" (toggleControls)="showValues=!showValues"/>}
</div>
<div class="reader" [class.large]="large">
 <div class="bar">
 <strong>{{(chat && viewer.state.selectedNode()?.label) || viewer.state.selectedNode()?.domainId || 'CodeCompass'}}</strong>
 <button (click)="large=!large" [attr.aria-pressed]="large" aria-label="Schrift vergrößern">{{large?'A−':'A+'}}</button>
 <button class="talk" (click)="toggleChat()" [attr.aria-expanded]="chat">{{chat?'Chat zu':'Chat öffnen'}}</button>
 <button aria-label="Karte schließen" (click)="chat=false;viewer.state.clearSelection()">✕</button>
 </div>
 @if(viewer.state.selectedNode(); as selected){
 <h3 class="detail-title">{{selected.label}}</h3>
 @if(selected.content){<p class="explain">{{selected.content}}</p>}
 }
 <cc-chat [catalog]="catalog" [hidden]="!chat" [node]="viewer.state.selectedNode()"/>
</div>
</app-graph-viewer>
@if(viewer.state.selectedNode(); as n){
<footer>
@if(current[0]==='domains'){<button (click)="show('domain',n.label)">Domäne öffnen →</button>}
@else{
<button (click)="go(n.id)">Umgebung öffnen</button>
<button (click)="show('domain',n.domainId||'')">{{n.domainId}}</button>
@if(n.file){<button (click)="show('file',n.file)">Datei öffnen</button>}
<select aria-label="Verknüpfungen" (change)="follow($any($event.target))"><option value="">Verknüpfungen ({{atlas.adjacent.get(n.id)?.length}})</option>
@for(e of atlas.adjacent.get(n.id);track $index){
@let other=e.source_id===n.id?e.target_id:e.source_id;
<option [value]="other">{{e.source_id===n.id?'→':'←'}} {{e.relation}} · {{atlas.nodes.get(other)?.attributes?.['name']}}</option>
}</select>
}
</footer>}
</article>

</main>
`})
class MapApp{
 readonly start=start;catalog=(initial as any).qwenCatalog??{};
 @ViewChild(GraphViewerComponent) viewer?:GraphViewerComponent;
 cd=inject(ChangeDetectorRef);
 atlas=new Atlas(normalize(initial,'CodeCompass'));
 view:Graph=this.atlas.overview;
 lessons=this.count();
 caption='Domänen · statische Verknüpfungen';
 labels=true;
 hidden=new Set<string>();
 questions=['Was soll gezeigt werden?', 'Welcher Satz genügt?', 'Was liefert die allgemeinere Aussage?', 'Was haben Primzahlen damit zu tun?', 'Welche Abweichung wird gemessen?'];
 tour=this.route();
 route(){
  const path=[start,'lean:Main.lean:4::riemannHypothesis','lean:New/Main.lean:174::New.grh','lean:New/Main.lean:149::eventually_primeError_le_rpow','lean:New/Endgame/PrimeError.lean:38::primeError'];
  return path.every((k,i)=>this.atlas.nodes.has(k)&&(!i||this.atlas.adjacent.get(k)?.some(e=>e.source_id===path[i-1]&&e.target_id===k&&e.relation==='references')))?path:[];
 }
 step(j:number){if(this.tour[j])this.show('tour',String(j))}
 choose(el:HTMLSelectElement){const d=el.value;el.selectedIndex=0;if(d)this.show('domain',d)}
 toggle(k:string){
  if(this.hidden.has(k))this.hidden.delete(k);else this.hidden.add(k);
  this.show(this.current[0],this.current[1],false);
 }
 large=false;
 toggleChat(){
  this.chat=!this.chat;
  if(!this.chat){document.querySelector('.gv-detail')?.scrollTo(0,0);return}
  requestAnimationFrame(()=>{
    const panel=document.querySelector<HTMLElement>('.gv-detail');
    panel?.scrollIntoView({block:'nearest'});
    const el=panel?.querySelector<HTMLElement>('cc-chat');
    if(panel&&el)panel.scrollTop+=el.getBoundingClientRect().top-panel.getBoundingClientRect().top-105;
  })
 }
 modes=[{id:'map',name:'Karte'},{id:'zeta',name:'ζ Zeta'},{id:'overlay',name:'Overlay'}];
 mode=location.hash==='#zeta'?'zeta':location.hash==='#overlay'?'overlay':'map';
 visited=this.mode!=='map';target='graph';opacity=62;measure=false;showValues=false;
 maximized=false;
 showMode(id:string){
  this.mode=id;
  if(id!=='map')this.visited=true;
  this.viewer?.setViewMode('3d');
  if(id==='overlay')this.target='graph';
  try{window.history.replaceState(null,'',location.pathname+location.search+(id==='map'?'':'#'+id))}catch{}
  window.scrollTo(0,0);
 }
 @HostListener('window:hashchange') readMode(){this.showMode(['#overlay','#zeta'].includes(location.hash)?location.hash.slice(1):'map')}
 @HostListener('document:fullscreenchange') syncFull(){this.maximized=!!document.fullscreenElement;this.cd.markForCheck()}
 @HostListener('document:keydown.escape') escape(){if(!document.fullscreenElement)this.maximized=false}
 async zoomView(){
  this.maximized=!this.maximized;
  if(this.maximized){
   this.viewer?.setViewMode('3d');
   try{await document.documentElement.requestFullscreen()}catch{/* CSS keeps the viewport filled. */}
  }else if(document.fullscreenElement)await document.exitFullscreen().catch(()=>{});
 }
 chat=false;error=signal('');matches:Node[]=[];
 history:string[][]=[];current=['domains',''];
 count(){return this.atlas.raw.nodes.filter(n=>n.attributes['Karte']).length}
 find(q:string){
  const k=q.trim().toLowerCase();
  this.matches=k?this.atlas.raw.nodes.filter(n=>[n.attributes['name'],n.attributes['content'],n.attributes['file']].some(s=>s.toLowerCase().includes(k))||String(n.attributes['Karte'])===k).slice(0,30):[];
  this.error.set(k&&!this.matches.length?'Keine Treffer':'');
 }
 follow(el:HTMLSelectElement){const id=el.value;el.selectedIndex=0;if(id)this.go(id)}
 go(id:string){this.show('near',id)}
 back(){const last=this.history.pop();if(last)this.show(last[0],last[1],false)}
 show(mode:string,id='',save=true){
  this.matches=[];this.error.set('');
  const a=this.atlas,all=a.raw.nodes;
  const graph=mode==='tour'?a.subset(this.tour.map(k=>a.nodes.get(k)!)):mode==='domains'?(this.hidden.size?new Atlas({...a.raw,edges:a.raw.edges.filter(e=>!this.hidden.has(e.relation))}).overview:a.overview):mode==='all'?a.raw:mode==='near'?a.around(id):
    a.subset(all.filter(n=>mode==='files'?/(^|_)file$/.test(n.node_type)||n.node_id.startsWith('file:'):
    mode==='file'?n.attributes['file']===id:mode==='domain'?n.attributes['domain_id']===id:n.attributes['Karte']));
  if(!graph.nodes.length){this.error.set('Für diese Ebene gibt es keine Knoten.');return}
  if(save)this.history.push(this.current);
  this.current=[mode,id];
  this.caption=mode==='near'?a.nodes.get(id)!.attributes['name']:id||({domains:'Domänen',files:'Dateien',lessons:'Lernkarten',all:'Gesamtgraph'} as Record<string,string>)[mode];
  this.view={...graph,edges:graph.edges.filter(e=>!this.hidden.has(e.relation))};
  if(mode==='tour')this.caption='Statische Verweiskette';
  this.cd.detectChanges();
  const st=this.viewer?.state;
  if((mode==='near'||mode==='tour')&&st)st.selectNode(st.graph()?.nodes.find(n=>n.id===(mode==='tour'?this.tour[+id]:id))??null);
 }
 async read(input:HTMLInputElement){
  const f=input.files?.[0];if(!f)return;
  try{
   const next=new Atlas(normalize(JSON.parse(await f.text()),f.name));
   this.atlas=next;this.tour=this.route();this.history=[];this.lessons=this.count();this.show(next.domains.size===1?'all':'domains','',false);
  }catch(e){this.error.set('Import fehlgeschlagen. '+String(e))}
  finally{input.value=''}
 }
}
let initial:unknown;
async function run(){
 const bytes=Uint8Array.from(atob(document.getElementById('payload')!.textContent!),c=>c.charCodeAt(0));
 initial=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json();
 await bootstrapApplication(MapApp,{providers:[provideZonelessChangeDetection()]});
}
run().catch(e=>{document.body.textContent='Start fehlgeschlagen. '+e;console.error(e)});
