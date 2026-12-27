import {AfterViewInit,Component,ElementRef,Input,Output,EventEmitter,OnChanges,OnDestroy,SimpleChanges,ViewChild} from '@angular/core';
import {magnitude,zeros} from './zeta';
import {demoKind,demos,explanation,experiments,isDiscrete,predictionFor,Kind,LabSource} from './function-demos';
@Component({selector:'cc-function-lab',standalone:true,template:`
<section class="lab" aria-label="Interaktive 3D-Lernreise">
<div class="labhead"><img [src]="portrait" alt=""><div><strong>{{actor}} · 3D-Lernreise</strong><small>Zum Thema: {{topic}}</small></div><button (click)="closed.emit()" aria-label="3D-Lernreise schließen">✕</button></div>
<h3>{{demo.name}}</h3>
@if(source){<div class="source"><b>Dein Ausgangspunkt:</b> {{source.title}} · {{source.heading}} @if(source.via){<small>Verknüpft über {{source.via}}</small>}<a [href]="source.url" target="_blank" rel="noopener noreferrer">Wikipedia-Revision {{source.revision}} ↗</a><small>Die Simulation veranschaulicht einen Begriff, nicht den vollständigen Artikel. Für Quellen im KI-Chat verwende „+ In den Chat“.</small></div>}
@if(kind==='square'){<small class="fallback">Für dieses Thema gibt es noch kein eigenes geprüftes Experiment. Du siehst ein allgemeines Beispiel.</small>}
<small>Didaktisches Experiment zum Thema, keine exakte Darstellung oder Verifikation eines Lean-Lemmas.</small>
<b class="formula">{{demo.formula}}</b>
<div class="plot"><canvas #canvas aria-label="Drehbare 3D-Funktionsfläche" (pointerdown)="down($event)" (pointermove)="drag($event)" (pointerup)="up($event)" (pointercancel)="cancel()"></canvas><div class="legend">Ziehen = drehen · Tippen = messen @if(comparison){ · Blau = vorher · Rot = nachher}</div></div>
<div class="sliders">
<label>{{demo.labels[0]}} <input type="range" [attr.aria-label]="demo.labels[0]+' Messregler'" [min]="demo.x[0]" [max]="demo.x[1]" [step]="kind==='zeta' ? 0.001 : 0.1" [value]="x" (input)="measure(+$any($event.target).value,y)"><b>{{number(x)}}</b></label>
<label>{{demo.labels[1]}} <input type="range" [attr.aria-label]="demo.labels[1]+' Messregler'" [min]="demo.y[0]" [max]="demo.y[1]" [step]="discrete()?1:kind==='sine'?'any':kind==='zeta' ? 0.001 : 0.1" [value]="y" (input)="measure(x,+$any($event.target).value)"><b>{{number(y)}}</b></label></div>
<output class="measurement" aria-live="polite">{{demo.labels[0]}} = {{number(x)}} · {{demo.labels[1]}} = {{number(y)}} · Höhe = {{number(value())}}</output>
<div class="prediction" aria-label="Messauftrag">
<strong>{{actor}} · Messauftrag, Lernstufe {{level+1}}</strong>
<p>{{predictionIntro()}}</p>
<p>Start: {{demo.labels[0]}}={{number(experiment.from[0])}} · {{demo.labels[1]}}={{number(experiment.from[1])}} → Ziel: {{demo.labels[0]}}={{number(experiment.to[0])}} · {{demo.labels[1]}}={{number(experiment.to[1])}}</p>
<p><b>{{prediction.question}}</b> Wähle erst eine Vermutung, dann führe das Experiment aus.</p>
<div class="actions" role="group" aria-label="Vorhersage">@for(option of prediction.choices;track option;let i=$index){<button [attr.aria-pressed]="predicted===i" (click)="predict(i)">{{option}}</button>}</div>
@if(predictionFeedback){<p class="prediction-feedback" role="status">{{predictionFeedback}}</p>}
</div>
<div class="actions"><button (click)="start()">Beispiel zurücksetzen</button><button (click)="runExperiment()">{{experiment.label}}</button>@if(comparison){<div class="comparison" aria-live="polite">{{comparison}}</div>}</div>
<div class="stages"><button [attr.aria-pressed]="step===0" (click)="go(0)">1 · Verstehen</button><button [attr.aria-pressed]="step===1" (click)="go(1)">2 · Experiment</button><button [attr.aria-pressed]="step===2" (click)="go(2)">3 · Kurztest</button></div>
<p class="text" aria-live="polite">{{narration()}}</p>
@if(step===2){<p>{{demo.question}}</p>@for(a of demo.answers;track a;let j=$index){<button class="answer" (click)="answer(j)">{{a}}</button>}<p role="status">{{feedback}}</p>}
<div class="actions"><button (click)="say()">▷ {{actor}} erzählt</button><button (click)="go((step+1)%3)">{{step===2?'Wiederholen':'Weiter →'}}</button></div>
<small>Messwerte fließen nur bei einer von dir gestarteten Chat-Anfrage mit ein. Das Experiment ersetzt keine formale Verifikation.</small>
</section>`,styles:[`
:host{display:block;max-width:100%;margin:12px 0}.lab{box-sizing:border-box;border:1px solid #b6d5d5;border-radius:16px;background:#f1fbfa;padding:12px;color:#183748;overflow:hidden}.labhead{display:flex;align-items:center;gap:8px}.labhead img{width:53px;height:53px;object-fit:contain;filter:drop-shadow(0 2px 3px #8ba7a7)}.labhead div{flex:1;min-width:0}.labhead strong{font-size:17px}.labhead small,small{display:block;line-height:1.45;color:#435b6d}.plot{height:clamp(240px,44vw,420px);position:relative;background:#102239;border-radius:10px;overflow:hidden;margin:12px 0}.plot canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}.legend{position:absolute;bottom:7px;left:8px;color:#d4eeee;font-size:12px;pointer-events:none}.sliders{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:7px}.sliders label{display:grid;grid-template-columns:1fr auto;align-items:center;font-size:13px;font-weight:650;gap:4px}.sliders input{grid-column:1/-1;width:100%;accent-color:#087866}.measurement{display:block;padding:9px;border-radius:8px;background:#d6f1e8;font-weight:700;font-variant-numeric:tabular-nums;margin:10px 0}.actions,.stages{display:flex;gap:6px;flex-wrap:wrap;margin:7px 0}.lab button{border:1px solid #a7cfca;border-radius:8px;background:white;color:#17474a;padding:8px;cursor:pointer;min-height:40px;font:inherit;font-size:14px}.lab button[aria-pressed=true]{background:#087866;color:white}.answer{margin-right:6px}.text{line-height:1.55}.formula{font-size:16px;overflow-wrap:anywhere}h3{margin:8px 0;font-size:18px}.source,.comparison{padding:9px;background:#fff;border:1px solid #c6dbd6;border-radius:8px;margin:6px 0;line-height:1.5;overflow-wrap:anywhere}.source a{display:block;color:#12665a}.comparison{flex-basis:100%}.fallback{color:#8e5311}.prediction{border:1px solid #a7cfca;border-radius:10px;padding:10px;background:#fff;margin:12px 0}.prediction p{margin:6px 0;line-height:1.45}.prediction-feedback{font-weight:650;color:#17474a}
`]})
export class FunctionLab implements AfterViewInit,OnChanges,OnDestroy{
 @Input() topic='';@Input() source?:LabSource;@Input() actor='Ananta';@Input() portrait='';@Input() level=0;
 @Output() tell=new EventEmitter<string>();@Output() measured=new EventEmitter<string>();@Output() attempted=new EventEmitter<boolean>();@Output() closed=new EventEmitter<void>();
 @ViewChild('canvas') canvas?:ElementRef<HTMLCanvasElement>;
 kind:Kind='square';demo=demos.square;predicted?:number;predictionFeedback='';x=1;y=2;step=0;feedback='';zeros=zeros;comparison='';private previousPoint?:[number,number];
 get experiment(){return experiments[this.kind]}
 get prediction(){return predictionFor(this.kind,Math.max(0,Math.min(4,this.level)))}
 predict(i:number){this.predicted=i;this.predictionFeedback='Vermutung gespeichert – miss jetzt den zweiten Punkt.'}
 predictionIntro(){const roles=this.actor==='Luna'?'Prüfe meine Vermutung an der Messung.':this.actor==='Infinity'?'Stell dir den Weg vom blauen zum roten Punkt vor.':'Berechne oder schätze die Änderung aus der Formel.';
 const hints=[' Beobachte, ob sich die sichtbare Höhe verändert.',' Vergleiche beide Eingaben.',' Berechne die numerische Differenz mit der Formel.',' Achte auf Vorzeichen und Definitionsbereich.',' Unterscheide Messbeispiel, allgemeine Identität und Voraussetzungen.'];
 return roles+hints[Math.max(0,Math.min(4,this.level))]}

 discrete(){return isDiscrete(this.kind)}
 yaw=.66;pitch=.47;private observer?:ResizeObserver;private pointer?:{x:number,y:number,yaw:number,pitch:number};private grid:{x:number,y:number,z:number}[][]=[];private lo=0;private hi=1;
 private projected:{x:number,y:number,px:number,py:number}[]=[];
 ngOnChanges(changes:SimpleChanges){if(changes['topic']||changes['source']){this.kind=demoKind(this.topic);this.demo=demos[this.kind];this.makeGrid();this.step=0;this.feedback='';this.comparison='';this.start()}else {if(changes['level']){this.predicted=undefined;this.predictionFeedback=''}this.draw()}}
 ngAfterViewInit(){this.observer=new ResizeObserver(()=>this.draw());if(this.canvas)this.observer.observe(this.canvas.nativeElement);this.draw()}
 ngOnDestroy(){this.observer?.disconnect()}
 number(v:number){return (Math.abs(v)<.00001&&v!==0?v.toExponential(2):Number(v.toFixed(this.kind==='zeta'?5:3)).toString()).replace('.',',')}
 value(){return this.demo.f(this.x,this.y)}
 start(){this.predicted=undefined;this.predictionFeedback='';this.comparison='';this.previousPoint=undefined;this.yaw=.66;this.pitch=.47;this.measure(...this.demo.start)}
 measure(x:number,y:number){this.predictionFeedback='';this.comparison='';this.previousPoint=undefined;this.x=Math.max(this.demo.x[0],Math.min(this.demo.x[1],x));this.y=Math.max(this.demo.y[0],Math.min(this.demo.y[1],this.discrete()?Math.round(y):y));this.draw();this.measured.emit(this.context())}
 context(){return 'Thema: '+this.topic.slice(0,120)+'. Visualisierung: '+this.demo.formula+'. '+this.demo.labels[0]+'='+this.number(this.x)+', '+this.demo.labels[1]+'='+this.number(this.y)+', Höhe='+this.number(this.value())+'. '+(this.comparison?this.comparison+' ':'')+'Didaktisches Beispiel, kein Beweis.'}
 narration(){const first=this.actor==='Luna'?'Prüfe, welche Aussage dieses Beispiel wirklich zeigt. ':this.actor==='Infinity'?'Stell dir die Höhe als Ergebnis der Rechnung vor. ':'Wir verbinden die Formel mit ihrer sichtbaren Struktur. ';
 const level=['',' Erkläre die Veränderung mit der Formel.',' Unterscheide Eingabe, Ausgabe und Abhängigkeit.',' Prüfe die Parameter und Voraussetzungen.',' Prüfe Definitionsbereich, Randfälle und die Reichweite des Beispiels.'][Math.max(0,Math.min(4,this.level))];
 if(this.step===2)return first+'Beantworte die Frage über das Experiment.'+level;
 if(this.step===1)return first+this.context()+ ' '+(this.comparison||'Verändere einen Regler und beobachte den roten Punkt. Nutze das geführte Experiment, um zwei Punkte zu vergleichen.')+level;
 return first+this.demo.formula+'. '+explanation[this.kind]+' Dreh die Fläche oder tippe auf einen Messpunkt.'+level;
 }
 runExperiment(){const e=this.experiment;const a=this.demo.f(...e.from),b=this.demo.f(...e.to);this.measure(...e.to);this.previousPoint=e.from;this.draw();this.comparison='Vorher: '+this.number(a)+' · Nachher: '+this.number(b)+'. '+e.observe;this.step=1;this.feedback='';if(this.predicted!==undefined){const p=this.prediction;this.predictionFeedback=(this.predicted===p.correct?'Richtig vorhergesagt! ':'Vergleiche deine Vermutung mit der Messung. ')+ 'Gemessene Änderung: '+this.number(p.delta)+'. '+e.observe;}
 this.measured.emit(this.context());this.tell.emit(this.narration()+(this.predictionFeedback?' '+this.predictionFeedback:''))}
 say(){this.tell.emit(this.narration()+(this.step===2?' '+this.demo.question:''))}
 go(n:number){this.step=n;this.feedback='';this.say()}
 answer(i:number){const ok=i===this.demo.correct;this.feedback=(ok?'Richtig! ':'Schau noch einmal: ')+this.demo.feedback;this.attempted.emit(ok);this.tell.emit(this.feedback)}
 down(e:PointerEvent){this.pointer={x:e.clientX,y:e.clientY,yaw:this.yaw,pitch:this.pitch};this.canvas?.nativeElement.setPointerCapture(e.pointerId)}
 drag(e:PointerEvent){const p=this.pointer;if(!p)return;this.yaw=p.yaw+(e.clientX-p.x)/150;this.pitch=Math.max(.15,Math.min(.95,p.pitch+(e.clientY-p.y)/250));this.draw()}
 up(e:PointerEvent){const p=this.pointer;this.pointer=undefined;if(!p||Math.hypot(e.clientX-p.x,e.clientY-p.y)>6)return;const rect=this.canvas!.nativeElement.getBoundingClientRect();const x=e.clientX-rect.left,y=e.clientY-rect.top;const near=this.projected.reduce<{x:number,y:number,px:number,py:number}|undefined>((a,b)=>!a||Math.hypot(b.px-x,b.py-y)<Math.hypot(a.px-x,a.py-y)?b:a,undefined);if(near)this.measure(near.x,near.y)}
 cancel(){this.pointer=undefined}
 private makeGrid(){const nx=32,ny=this.discrete()?this.demo.y[1]-this.demo.y[0]:28;this.grid=Array.from({length:ny+1},(_,j)=>Array.from({length:nx+1},(_,i)=>{const x=this.demo.x[0]+(this.demo.x[1]-this.demo.x[0])*i/nx,y=this.demo.y[0]+(this.demo.y[1]-this.demo.y[0])*j/ny;return{x,y,z:this.demo.f(x,y)}}));const vals=this.grid.flat().map(p=>p.z);this.lo=Math.min(0,...vals);this.hi=Math.max(0,...vals);if(this.hi===this.lo)this.hi=this.lo+1}
 draw(){const el=this.canvas?.nativeElement,ctx=el?.getContext('2d');if(!el||!ctx||!this.grid.length)return;const w=el.clientWidth,h=el.clientHeight;if(!w||!h)return;const d=Math.min(2,window.devicePixelRatio||1);if(el.width!==Math.round(w*d)||el.height!==Math.round(h*d)){el.width=Math.round(w*d);el.height=Math.round(h*d)}ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
 const scale=Math.min(w*.31,h*.32),cos=Math.cos(this.yaw),sin=Math.sin(this.yaw),cp=Math.cos(this.pitch),sp=Math.sin(this.pitch);
 const proj=(x:number,y:number,z:number)=>{const a=2*(x-this.demo.x[0])/(this.demo.x[1]-this.demo.x[0])-1,b=2*(y-this.demo.y[0])/(this.demo.y[1]-this.demo.y[0])-1,c=1.5*(z-this.lo)/(this.hi-this.lo)-.55;const u=cos*a-sin*b,v=sin*a+cos*b;return{x:w/2+scale*u,y:h*.59+scale*(sp*v-cp*c),depth:cp*v+sp*c}};
 const rows=this.grid.map(r=>r.map(p=>({...p,...{p:proj(p.x,p.y,p.z)}})));this.projected=rows.flat().map(p=>({x:p.x,y:p.y,px:p.p.x,py:p.p.y}));const cells:{ps:ReturnType<typeof proj>[],depth:number,z:number}[]=[];
 if(!this.discrete())for(let j=0;j<rows.length-1;j++)for(let i=0;i<rows[j].length-1;i++){const ps=[rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]];cells.push({ps:ps.map(q=>q.p),depth:ps.reduce((s,q)=>s+q.p.depth,0),z:ps.reduce((s,q)=>s+q.z,0)/4})}
 cells.sort((a,b)=>a.depth-b.depth);for(const cell of cells){const q=(cell.z-this.lo)/(this.hi-this.lo);ctx.beginPath();cell.ps.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.closePath();ctx.fillStyle='hsl('+Math.round(220-170*q)+' 68% '+Math.round(36+28*q)+'%)';ctx.fill();ctx.strokeStyle='#c9e8ed30';ctx.lineWidth=.6;ctx.stroke()}
 if(this.discrete())for(const [i,row] of rows.entries()){ctx.beginPath();row.forEach((p,j)=>j?ctx.lineTo(p.p.x,p.p.y):ctx.moveTo(p.p.x,p.p.y));ctx.strokeStyle=['#74e3d3','#ffbf63','#ee9cec'][i%3];ctx.lineWidth=3;ctx.stroke()}
 const axes=[[this.demo.x[0],this.demo.y[0],this.lo],[this.demo.x[1],this.demo.y[0],this.lo],[this.demo.x[0],this.demo.y[1],this.lo],[this.demo.x[0],this.demo.y[0],this.hi]];const o=proj(axes[0][0],axes[0][1],axes[0][2]);ctx.font='12px system-ui';ctx.textAlign='center';for(let i=1;i<4;i++){const p=proj(axes[i][0],axes[i][1],axes[i][2]);ctx.beginPath();ctx.moveTo(o.x,o.y);ctx.lineTo(p.x,p.y);ctx.strokeStyle='#e2f5fa';ctx.lineWidth=1.3;ctx.stroke();ctx.fillStyle='#e2f5fa';ctx.fillText([this.demo.labels[0],this.demo.labels[1],'Höhe'][i-1],Math.max(24,Math.min(w-24,p.x)),Math.max(14,Math.min(h-15,p.y-7)))}
 if(this.previousPoint){const [x,y]=this.previousPoint,q=proj(x,y,this.demo.f(x,y)),r=proj(this.x,this.y,this.value());ctx.beginPath();ctx.moveTo(q.x,q.y);ctx.lineTo(r.x,r.y);ctx.strokeStyle='#7adaff';ctx.lineWidth=2;ctx.stroke();ctx.beginPath();ctx.arc(q.x,q.y,7,0,2*Math.PI);ctx.fillStyle='#57c6ff';ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke()}
 const p=proj(this.x,this.y,this.value()),base=proj(this.x,this.y,this.lo);ctx.beginPath();ctx.moveTo(base.x,base.y);ctx.lineTo(p.x,p.y);ctx.strokeStyle='#ffb7a3';ctx.setLineDash([4,3]);ctx.stroke();ctx.setLineDash([]);ctx.beginPath();ctx.arc(p.x,p.y,7,0,2*Math.PI);ctx.fillStyle='#ff6a4f';ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke()
 }
}
