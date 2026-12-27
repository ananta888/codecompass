import {AfterViewInit,Component,ElementRef,Input,Output,EventEmitter,OnChanges,OnDestroy,SimpleChanges,ViewChild} from '@angular/core';
import {magnitude,zeros} from './zeta';
type Kind='sum'|'gaussian'|'zeta'|'threshold'|'square';
const explanation:Record<Kind,string>={sum:'Die Höhe entspricht der Summe zweier Zahlen: Positive und negative Werte können sich aufheben. Gleiche Summen bilden parallele Linien auf der Ebene.',gaussian:'Bei j=0 siehst du die symmetrische Glocke. Bei j=1 ändert die Multiplikation mit x das Vorzeichen links von null. Die zwei Kurven sind getrennte diskrete Fälle.',zeta:'σ ist der Realteil, t der Imaginärteil. Die Höhe zeigt den Betrag. Ein tiefer Messpunkt nahe null ist ein numerisches Beispiel, keine allgemeine Aussage.',threshold:'Die Höhe zeigt, wie viel Garantie G über oder unter einer verlangten Grenze r liegt. Hebe r an und beobachte den Abstand.',square:'Die Höhe wächst mit den Quadraten beider Eingaben; sie ist am Ursprung am niedrigsten. Dies ist ein allgemeines Funktionsbeispiel, keine Behauptung über den ausgewählten Artikel.'};
type Demo={name:string,formula:string,x:[number,number],y:[number,number],labels:[string,string],start:[number,number],question:string,answers:[string,string],correct:number,feedback:string,f:(x:number,y:number)=>number};
const demos:Record<Kind,Demo>={
 sum:{name:'Addition',formula:'f(x, y) = x + y',x:[-3,3],y:[-3,3],labels:['x','y'],start:[1,2],question:'Wenn x um 1 wächst und y gleich bleibt, was passiert mit der Summe?',answers:['Sie wächst um 1.','Sie verdoppelt sich immer.'],correct:0,feedback:'Die Höhe verändert sich linear: (x+1)+y = (x+y)+1.',f:(x,y)=>x+y},
 gaussian:{name:'Gauß-Glocke',formula:'f(x, j) = xʲ · exp(−πx²), j ∈ {0, 1}',x:[-2,2],y:[0,1],labels:['x','j'],start:[.5,0],question:'Was passiert bei x = 0, wenn j von 0 auf 1 wechselt?',answers:['Der Wert wird 0.','Der Wert bleibt 1.'],correct:0,feedback:'j=0 liefert exp(0)=1; j=1 multipliziert mit 0. Nur die beiden ganzzahligen j-Werte sind Teil der Definition.',f:(x,j)=>(j===0?1:x)*Math.exp(-Math.PI*x*x)},
 zeta:{name:'Riemannsche Zetafunktion',formula:'f(σ, t) = |ζ(σ + it)| (Näherung)',x:[0,1],y:[10,28],labels:['σ','t'],start:[.5,zeros[0]],question:'Beweisen drei gemessene Nullstellen auf σ = ½ die Riemannsche Vermutung?',answers:['Nein, nur diese Beispiele.','Ja, alle Nullstellen sind damit geprüft.'],correct:0,feedback:'Eine numerische Messung im Ausschnitt ist kein Beweis über sämtliche Nullstellen.',f:magnitude},
 threshold:{name:'Monotone Schranke',formula:'f(G, r) = G − r (Illustration)',x:[0,10],y:[0,10],labels:['Garantie G','Grenze r'],start:[8,5],question:'Bei einer Garantie G = 8: Erfüllt sie auch die kleinere Anforderung r = 5?',answers:['Ja, denn 8 ≥ 5.','Nein, weil 8 ≠ 5.'],correct:0,feedback:'Eine stärkere Garantie erfüllt die schwächere Anforderung. Die Fläche illustriert die Richtung, nicht die Definition von HasLargeSplit.',f:(x,y)=>x-y},
 square:{name:'Quadratische Funktion (allgemeines Beispiel)',formula:'f(x, y) = x² + y²',x:[-3,3],y:[-3,3],labels:['x','y'],start:[1,2],question:'Was ist der kleinste Wert der Funktion?',answers:['0 bei x=y=0.','−1 bei x=y=−1.'],correct:0,feedback:'Quadrate sind nichtnegativ. Die Schüssel illustriert ein Minimum; sie ist kein Beweis des ausgewählten Themas.',f:(x,y)=>x*x+y*y}
};
export function demoKind(topic:string):Kind{
 const t=topic.toLowerCase();
 if(/(^|\b)(summe|addition|addieren)(\b|$)/.test(t))return 'sum';
 if(/gaussianmonomial|gaussian monomial|gaußsche glocke|gauß-funktion|normalverteilung/.test(t))return 'gaussian';
 if(/zeta|riemann|nullstelle/.test(t))return 'zeta';
 if(/haslargesplit|depthbounds|monoton|untergrenze|schranke/.test(t))return 'threshold';
 return 'square'
}
@Component({selector:'cc-function-lab',standalone:true,template:`
<section class="lab" aria-label="Interaktive 3D-Lernreise">
<div class="labhead"><img [src]="portrait" alt=""><div><strong>{{actor}} · 3D-Lernreise</strong><small>Zum Thema: {{topic}}</small></div><button (click)="closed.emit()" aria-label="3D-Lernreise schließen">✕</button></div>
<h3>{{demo.name}}</h3>
<small>Didaktisches Experiment zum Thema, keine exakte Darstellung oder Verifikation eines Lean-Lemmas.</small>
<b class="formula">{{demo.formula}}</b>
<div class="plot"><canvas #canvas aria-label="Drehbare 3D-Funktionsfläche" (pointerdown)="down($event)" (pointermove)="drag($event)" (pointerup)="up($event)" (pointercancel)="cancel()"></canvas><div class="legend">Ziehen = drehen · Tippen = messen</div></div>
<div class="sliders">
<label>{{demo.labels[0]}} <input type="range" [attr.aria-label]="demo.labels[0]+' Messregler'" [min]="demo.x[0]" [max]="demo.x[1]" [step]="kind==='zeta' ? 0.001 : 0.1" [value]="x" (input)="measure(+$any($event.target).value,y)"><b>{{number(x)}}</b></label>
<label>{{demo.labels[1]}} <input type="range" [attr.aria-label]="demo.labels[1]+' Messregler'" [min]="demo.y[0]" [max]="demo.y[1]" [step]="kind==='gaussian'?1:kind==='zeta' ? 0.001 : 0.1" [value]="y" (input)="measure(x,+$any($event.target).value)"><b>{{number(y)}}</b></label></div>
<output class="measurement" aria-live="polite">{{demo.labels[0]}} = {{number(x)}} · {{demo.labels[1]}} = {{number(y)}} · Höhe = {{number(value())}}</output>
<div class="actions"><button (click)="start()">Beispiel zurücksetzen</button>@if(kind==='zeta'){<button (click)="measure(.5,zeros[0]);say()">Nullstelle 1 ↗</button>}@if(kind==='sum'){<button (click)="measure(x+1,y);say()">x + 1 ausprobieren</button>}@if(kind==='gaussian'){<button (click)="measure(0,1-y);say()">j wechseln bei x=0</button>}</div>
<div class="stages"><button [attr.aria-pressed]="step===0" (click)="go(0)">1 · Verstehen</button><button [attr.aria-pressed]="step===1" (click)="go(1)">2 · Experiment</button><button [attr.aria-pressed]="step===2" (click)="go(2)">3 · Kurztest</button></div>
<p class="text" aria-live="polite">{{narration()}}</p>
@if(step===2){<p>{{demo.question}}</p>@for(a of demo.answers;track a;let j=$index){<button class="answer" (click)="answer(j)">{{a}}</button>}<p role="status">{{feedback}}</p>}
<div class="actions"><button (click)="say()">▷ {{actor}} erzählt</button><button (click)="go((step+1)%3)">{{step===2?'Wiederholen':'Weiter →'}}</button></div>
<small>Messwerte fließen nur bei einer von dir gestarteten Chat-Anfrage mit ein. Das Experiment ersetzt keine formale Verifikation.</small>
</section>`,styles:[`
:host{display:block;max-width:100%;margin:12px 0}.lab{box-sizing:border-box;border:1px solid #b6d5d5;border-radius:16px;background:#f1fbfa;padding:12px;color:#183748;overflow:hidden}.labhead{display:flex;align-items:center;gap:8px}.labhead img{width:53px;height:53px;object-fit:contain;filter:drop-shadow(0 2px 3px #8ba7a7)}.labhead div{flex:1;min-width:0}.labhead strong{font-size:17px}.labhead small,small{display:block;line-height:1.45;color:#435b6d}.plot{height:clamp(240px,44vw,420px);position:relative;background:#102239;border-radius:10px;overflow:hidden;margin:12px 0}.plot canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}.legend{position:absolute;bottom:7px;left:8px;color:#d4eeee;font-size:12px;pointer-events:none}.sliders{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:7px}.sliders label{display:grid;grid-template-columns:1fr auto;align-items:center;font-size:13px;font-weight:650;gap:4px}.sliders input{grid-column:1/-1;width:100%;accent-color:#087866}.measurement{display:block;padding:9px;border-radius:8px;background:#d6f1e8;font-weight:700;font-variant-numeric:tabular-nums;margin:10px 0}.actions,.stages{display:flex;gap:6px;flex-wrap:wrap;margin:7px 0}.lab button{border:1px solid #a7cfca;border-radius:8px;background:white;color:#17474a;padding:8px;cursor:pointer;min-height:40px;font:inherit;font-size:14px}.lab button[aria-pressed=true]{background:#087866;color:white}.answer{margin-right:6px}.text{line-height:1.55}.formula{font-size:16px;overflow-wrap:anywhere}h3{margin:8px 0;font-size:18px}
`]})
export class FunctionLab implements AfterViewInit,OnChanges,OnDestroy{
 @Input() topic='';@Input() actor='Ananta';@Input() portrait='';@Input() level=0;
 @Output() tell=new EventEmitter<string>();@Output() measured=new EventEmitter<string>();@Output() attempted=new EventEmitter<boolean>();@Output() closed=new EventEmitter<void>();
 @ViewChild('canvas') canvas?:ElementRef<HTMLCanvasElement>;
 kind:Kind='square';demo=demos.square;x=1;y=2;step=0;feedback='';zeros=zeros;
 yaw=.66;pitch=.47;private observer?:ResizeObserver;private pointer?:{x:number,y:number,yaw:number,pitch:number};private grid:{x:number,y:number,z:number}[][]=[];private lo=0;private hi=1;
 private projected:{x:number,y:number,px:number,py:number}[]=[];
 ngOnChanges(changes:SimpleChanges){if(changes['topic']){this.kind=demoKind(this.topic);this.demo=demos[this.kind];this.makeGrid();this.step=0;this.feedback='';this.start()}else this.draw()}
 ngAfterViewInit(){this.observer=new ResizeObserver(()=>this.draw());if(this.canvas)this.observer.observe(this.canvas.nativeElement);this.draw()}
 ngOnDestroy(){this.observer?.disconnect()}
 number(v:number){return (Math.abs(v)<.00001&&v!==0?v.toExponential(2):Number(v.toFixed(this.kind==='zeta'?5:3)).toString()).replace('.',',')}
 value(){return this.demo.f(this.x,this.y)}
 start(){this.yaw=.66;this.pitch=.47;this.measure(...this.demo.start)}
 measure(x:number,y:number){this.x=Math.max(this.demo.x[0],Math.min(this.demo.x[1],x));this.y=Math.max(this.demo.y[0],Math.min(this.demo.y[1],this.kind==='gaussian'?Math.round(y):y));this.draw();this.measured.emit(this.context())}
 context(){return 'Visualisierung: '+this.demo.formula+'. '+this.demo.labels[0]+'='+this.number(this.x)+', '+this.demo.labels[1]+'='+this.number(this.y)+', Höhe='+this.number(this.value())+'. Didaktisches Beispiel, kein Beweis.'}
 narration(){const first=this.actor==='Luna'?'Prüfe, welche Aussage dieses Beispiel wirklich zeigt. ':this.actor==='Infinity'?'Stell dir die Höhe als Ergebnis der Rechnung vor. ':'Wir verbinden die Formel mit ihrer sichtbaren Struktur. ';
 const level=['',' Erkläre die Veränderung mit der Formel.',' Unterscheide Eingabe, Ausgabe und Abhängigkeit.',' Prüfe die Parameter und Voraussetzungen.',' Prüfe Definitionsbereich, Randfälle und die Reichweite des Beispiels.'][Math.max(0,Math.min(4,this.level))];
 if(this.step===2)return first+'Beantworte die Frage über das Experiment.'+level;
 if(this.step===1)return first+this.context()+' Verändere einen Regler und beobachte den roten Punkt.'+level;
 return first+this.demo.formula+'. '+explanation[this.kind]+' Dreh die Fläche oder tippe auf einen Messpunkt.'+level;
 }
 say(){this.tell.emit(this.narration()+(this.step===2?' '+this.demo.question:''))}
 go(n:number){this.step=n;this.feedback='';this.say()}
 answer(i:number){const ok=i===this.demo.correct;this.feedback=(ok?'Richtig! ':'Schau noch einmal: ')+this.demo.feedback;this.attempted.emit(ok);this.tell.emit(this.feedback)}
 down(e:PointerEvent){this.pointer={x:e.clientX,y:e.clientY,yaw:this.yaw,pitch:this.pitch};this.canvas?.nativeElement.setPointerCapture(e.pointerId)}
 drag(e:PointerEvent){const p=this.pointer;if(!p)return;this.yaw=p.yaw+(e.clientX-p.x)/150;this.pitch=Math.max(.15,Math.min(.95,p.pitch+(e.clientY-p.y)/250));this.draw()}
 up(e:PointerEvent){const p=this.pointer;this.pointer=undefined;if(!p||Math.hypot(e.clientX-p.x,e.clientY-p.y)>6)return;const rect=this.canvas!.nativeElement.getBoundingClientRect();const x=e.clientX-rect.left,y=e.clientY-rect.top;const near=this.projected.reduce<{x:number,y:number,px:number,py:number}|undefined>((a,b)=>!a||Math.hypot(b.px-x,b.py-y)<Math.hypot(a.px-x,a.py-y)?b:a,undefined);if(near)this.measure(near.x,near.y)}
 cancel(){this.pointer=undefined}
 private makeGrid(){const nx=32,ny=this.kind==='gaussian'?1:28;this.grid=Array.from({length:ny+1},(_,j)=>Array.from({length:nx+1},(_,i)=>{const x=this.demo.x[0]+(this.demo.x[1]-this.demo.x[0])*i/nx,y=this.demo.y[0]+(this.demo.y[1]-this.demo.y[0])*j/ny;return{x,y,z:this.demo.f(x,y)}}));const vals=this.grid.flat().map(p=>p.z);this.lo=Math.min(0,...vals);this.hi=Math.max(0,...vals);if(this.hi===this.lo)this.hi=this.lo+1}
 draw(){const el=this.canvas?.nativeElement,ctx=el?.getContext('2d');if(!el||!ctx||!this.grid.length)return;const w=el.clientWidth,h=el.clientHeight;if(!w||!h)return;const d=Math.min(2,window.devicePixelRatio||1);if(el.width!==Math.round(w*d)||el.height!==Math.round(h*d)){el.width=Math.round(w*d);el.height=Math.round(h*d)}ctx.setTransform(d,0,0,d,0,0);ctx.clearRect(0,0,w,h);
 const scale=Math.min(w*.31,h*.32),cos=Math.cos(this.yaw),sin=Math.sin(this.yaw),cp=Math.cos(this.pitch),sp=Math.sin(this.pitch);
 const proj=(x:number,y:number,z:number)=>{const a=2*(x-this.demo.x[0])/(this.demo.x[1]-this.demo.x[0])-1,b=2*(y-this.demo.y[0])/(this.demo.y[1]-this.demo.y[0])-1,c=1.5*(z-this.lo)/(this.hi-this.lo)-.55;const u=cos*a-sin*b,v=sin*a+cos*b;return{x:w/2+scale*u,y:h*.59+scale*(sp*v-cp*c),depth:cp*v+sp*c}};
 const rows=this.grid.map(r=>r.map(p=>({...p,...{p:proj(p.x,p.y,p.z)}})));this.projected=rows.flat().map(p=>({x:p.x,y:p.y,px:p.p.x,py:p.p.y}));const cells:{ps:ReturnType<typeof proj>[],depth:number,z:number}[]=[];
 if(this.kind!=='gaussian')for(let j=0;j<rows.length-1;j++)for(let i=0;i<rows[j].length-1;i++){const ps=[rows[j][i],rows[j][i+1],rows[j+1][i+1],rows[j+1][i]];cells.push({ps:ps.map(q=>q.p),depth:ps.reduce((s,q)=>s+q.p.depth,0),z:ps.reduce((s,q)=>s+q.z,0)/4})}
 cells.sort((a,b)=>a.depth-b.depth);for(const cell of cells){const q=(cell.z-this.lo)/(this.hi-this.lo);ctx.beginPath();cell.ps.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.closePath();ctx.fillStyle='hsl('+Math.round(220-170*q)+' 68% '+Math.round(36+28*q)+'%)';ctx.fill();ctx.strokeStyle='#c9e8ed30';ctx.lineWidth=.6;ctx.stroke()}
 if(this.kind==='gaussian')for(const [i,row] of rows.entries()){ctx.beginPath();row.forEach((p,j)=>j?ctx.lineTo(p.p.x,p.p.y):ctx.moveTo(p.p.x,p.p.y));ctx.strokeStyle=i?'#ffbf63':'#74e3d3';ctx.lineWidth=3;ctx.stroke()}
 const axes=[[this.demo.x[0],this.demo.y[0],this.lo],[this.demo.x[1],this.demo.y[0],this.lo],[this.demo.x[0],this.demo.y[1],this.lo],[this.demo.x[0],this.demo.y[0],this.hi]];const o=proj(axes[0][0],axes[0][1],axes[0][2]);ctx.font='12px system-ui';ctx.textAlign='center';for(let i=1;i<4;i++){const p=proj(axes[i][0],axes[i][1],axes[i][2]);ctx.beginPath();ctx.moveTo(o.x,o.y);ctx.lineTo(p.x,p.y);ctx.strokeStyle='#e2f5fa';ctx.lineWidth=1.3;ctx.stroke();ctx.fillStyle='#e2f5fa';ctx.fillText([this.demo.labels[0],this.demo.labels[1],'Höhe'][i-1],Math.max(24,Math.min(w-24,p.x)),Math.max(14,Math.min(h-15,p.y-7)))}
 const p=proj(this.x,this.y,this.value()),base=proj(this.x,this.y,this.lo);ctx.beginPath();ctx.moveTo(base.x,base.y);ctx.lineTo(p.x,p.y);ctx.strokeStyle='#ffb7a3';ctx.setLineDash([4,3]);ctx.stroke();ctx.setLineDash([]);ctx.beginPath();ctx.arc(p.x,p.y,7,0,2*Math.PI);ctx.fillStyle='#ff6a4f';ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke()
 }
}
