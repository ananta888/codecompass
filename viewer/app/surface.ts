import type {Branch} from './guide';
import {Input,Output,EventEmitter,Component,ElementRef,ViewChild,AfterViewInit,OnDestroy,signal} from '@angular/core';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {magnitude,zeros} from './zeta';

@Component({selector:'zeta-layer',standalone:true,template:`
<div class="surface" #box>
@if(journey){
<svg class="trail" [style.opacity]="measuring ? 0.1:1" aria-hidden="true"><path class="shadow"/><path class="thread"/></svg>
@for(item of markers;track item.node.node_id;let i=$index){
<button class="pin35" [style.opacity]="measuring ? 0.25:1" [class.chosen]="focus===i" [attr.aria-label]="(offset+i+1)+' · '+item.node.attributes['name']" [title]="item.node.attributes['name']" (click)="jump.emit(item)">{{offset+i+1}}</button>
}
<button class="pet" [attr.aria-label]="speaker+' erklärt die Auswahl'" [class.speaking]="speaking" (click)="repeat.emit()"><img alt="" [src]="portrait" draggable="false"></button>
<button class="home35" aria-label="Ansicht zurücksetzen" (click)="reset()">↺</button>
}
@if(compact){<button class="back" (click)="toggleControls.emit()">{{controls?'Werte aus':'Werte'}}</button>}</div>
<section [hidden]="!controls">
<b>ζ(σ + it) · Betrag</b> <button (click)="reset()">Ansicht zurücksetzen</button>
<div style="background:linear-gradient(90deg,#263cbb,#b44991,#f2634c,#ffac33,#ffec84);height:9px;border-radius:6px;margin-top:8px"></div>
<div style="display:flex;justify-content:space-between"><span>0</span><span>1</span><span>2</span><span>3</span><span>4+</span></div>
<p>Die Höhe ist |ζ|. In den tiefsten Tälern erreicht sie null. Die helle Kurve folgt σ = ½. Gelb markiert Nullstellen, Rot deinen Messpunkt. Die Achsen sind unterschiedlich skaliert.</p>
@for(z of zeros; track z; let j=$index){<button (click)="move(.5,z)">Nullstelle {{j+1}}</button>}
<label>Reeller Teil σ <input type="range" min="0" max="1" step=".001" [value]="x" (input)="move(+$any($event.target).value,t)">{{x.toFixed(3)}}</label>
<label>Imaginärteil t <input type="range" min="10" max="28" step=".001" [value]="t" (input)="move(x,+$any($event.target).value)">{{t.toFixed(5)}}</label>
<output> |ζ| ≈ {{value().toPrecision(5)}} </output> · Näherung im Ausschnitt
@if(failed()){<p>3D mit Canvas · Zum Drehen ziehen, zum Messen tippen.</p>}
</section>`,styles:[`
.trail{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:2;fill:none;stroke-linecap:round;stroke-linejoin:round}
.shadow{stroke:#5a285970;stroke-width:6}.thread{stroke:#fff4a8;stroke-width:3;stroke-dasharray:3 8;animation:travel 3s linear infinite}
@keyframes travel{to{stroke-dashoffset:-55}}
.surface .pin35,.surface .home35,.surface .pet{position:absolute;left:0;top:0;z-index:3;min-height:0;margin:0;padding:0;display:grid;place-items:center;touch-action:manipulation}
.surface .pin35,.surface .home35{background:#fffaf0;color:#433051;border:2px solid #fff;width:35px;height:35px;border-radius:50%;box-shadow:0 3px 12px #29153055;font:750 16px system-ui}
.surface .home35{top:auto;bottom:8px;left:auto;right:9px;font-size:21px}
.surface .pin35.chosen,.surface .pin35:hover{background:#ffcb54;box-shadow:0 0 0 5px #ffd86650,0 3px 14px #39255a77}
.surface .pet{background:none;border:none;transition:transform .6s cubic-bezier(.16,.76,.25,1);filter:drop-shadow(0 6px 5px #34174342);width:clamp(62px,8vw,108px);height:auto}
.pet img{width:100%;display:block}.pet.speaking img{animation:bob .58s ease-in-out infinite alternate}
@keyframes bob{to{transform:translateY(-5px) rotate(4deg)}}
@media(prefers-reduced-motion:reduce){.surface .pet{transition:none}.pet.speaking img,.thread{animation:none}}
:host{display:flex;flex-direction:column;min-width:0;flex:1;background:#0f172a;color:#ecfeff}
.back{position:absolute;z-index:2;top:7px;left:8px;padding:8px 12px}
@media(max-width:850px){:host{height:100dvh;flex:none;min-height:660px}section{font-size:16px!important}button{font-size:15px;min-height:39px}input{min-height:30px}}
.surface{flex:1;min-height:210px;overflow:hidden;position:relative}
section{padding:10px 16px;font:14px/1.45 system-ui;background:#17263d}p{margin:6px 0}
label{display:flex;gap:8px;align-items:center;margin:5px 0}input{flex:1;width:90px;accent-color:#5eead4}
button{color:white;background:#274460;border:1px solid #51718e;border-radius:6px;padding:5px;margin:2px;cursor:pointer}output{color:#5eead4}
`]})
export class Surface implements AfterViewInit,OnDestroy{
 @Input() measuring=false;@Input() journey=false;@Input() portrait='';@Input() speaker='';@Input() speaking=false;
 @Input() markers:Branch[]=[];@Input() offset=0;@Input() focus=0;
 @Output() jump=new EventEmitter<Branch>();@Output() repeat=new EventEmitter<void>();
 private raf=0;
 ngOnChanges(){
  cancelAnimationFrame(this.raf);
  if(this.journey)this.raf=requestAnimationFrame(()=>this.drawTrail())
 }
 drawTrail(){
  const box=this.box?.nativeElement;
  if(!this.journey||!box||!box.clientWidth||!this.camera.position.lengthSq())return;
  const w=box.clientWidth,h=box.clientHeight;
  const pins=Array.from(box.querySelectorAll<HTMLElement>('.pin35'));
  const pet=box.querySelector<HTMLElement>('.pet');
  if(!pet||!pins.length)return;
  this.camera.updateMatrixWorld();
  const project=(x:number,t:number)=>{
    const v=this.point(x,t).project(this.camera);
    return [(v.x+1)*w/2,(1-v.y)*h/2]
  };
  const path:string[]=[],placed:number[][]=[];
  const compact=h<410;
  const clamp=(x:number,lo:number,hi:number)=>Math.max(lo,Math.min(x,hi));
  let destination=[w/2,h/2];
  const mark=(j:number)=>{
    const u=j/Math.max(1,pins.length-1);
    return project(.5+.39*Math.sin(2*Math.PI*(u*1.35+.08)),11+u*16)
  };
  for(let i=0;i<pins.length;i++){
    const [x,y]=mark(i);
    let best=Infinity,chosen=[x,y];
    for(let k=0;k<110;k++){
      const radius=11*Math.sqrt(k),angle=k*2.4;
      const a=clamp(x+radius*Math.cos(angle),22,w-22),b=clamp(y+radius*Math.sin(angle),compact?33:72,h-42);
      const cost=Math.hypot(a-x,b-y)+placed.reduce((s,[u,v])=>s+Math.max(0,44-Math.hypot(a-u,b-v))*10,0);
      if(cost<best){best=cost;chosen=[a,b]}
      if(cost<1)break
    }
    const [a,b]=chosen;placed.push(chosen);
    if(i===this.focus)destination=chosen;
    pins[i].style.transform='translate('+Math.round(a-17.5)+'px,'+Math.round(b-17.5)+'px)';
    if(!i)path.push('M'+a+' '+b);
    else{
      const [m,n]=mark(i-.5);
      path.push('Q'+m+' '+n+' '+a+' '+b)
    }
    path.push('M'+a+' '+b+'L'+x+' '+y+'M'+a+' '+b);
  }
  for(const p of box.querySelectorAll('svg.trail path'))p.setAttribute('d',path.join(' '));
  if(this.measuring)destination=project(this.x,this.t);
  const size=pet.offsetWidth;
  let px=0,py=0,best=Infinity;
  for(let j=0;j<20;j++){
    const a=clamp(destination[0]+Math.cos(j*.314)*(.6*size+26),size/2+2,w-size/2-2);
    const b=clamp(destination[1]+Math.sin(j*.314)*(.6*size+26),size*.55+3,h-size*.55-28);
    const cost=placed.reduce((s,[u,v])=>s+Math.max(0,size*.53+22-Math.hypot(a-u,b-v)),0);
    if(cost<best){best=cost;px=a;py=b}
  }
  pet.style.transform='translate('+(px-size/2)+'px,'+(py-size*.54)+'px)'
 }
 @Input() controls=true;@Input() compact=false;@Output() toggleControls=new EventEmitter<void>();
 @ViewChild('box') box!:ElementRef<HTMLElement>;
 zeros=zeros;x=.5;t=zeros[0];value=signal(magnitude(this.x,this.t));failed=signal(false);
 scene=new T.Scene();camera=new T.PerspectiveCamera(42,1,.1,120);
 renderer?:T.WebGLRenderer;control?:OrbitControls;observer?:ResizeObserver;
 cursor=new T.Mesh(new T.SphereGeometry(.115),new T.MeshBasicMaterial({color:0xff674b,depthTest:false}));
 point=(x:number,t:number)=>new T.Vector3((x-.5)*5,magnitude(x,t),(19-t)/2);
 paint?:()=>void;
 draw=()=>{if(this.paint)this.paint();else this.renderer?.render(this.scene,this.camera);this.drawTrail()};
 // Reuse the same camera, geometry and ray picking on devices without WebGL 2.
 canvasView(el:HTMLCanvasElement,g:T.PlaneGeometry,cols:number,rows:number){
  const c=el.getContext('2d')!,pos=g.getAttribute('position'),colors=g.getAttribute('color');
  const points=Array.from({length:pos.count},(_,i)=>new T.Vector3().fromBufferAttribute(pos,i));
  const cells=Array.from({length:cols*rows},(_,i)=>{
   const a=i+Math.floor(i/cols),ids=[a,a+1,a+cols+2,a+cols+1],color=new T.Color(0);
   for(const k of ids)color.add(new T.Color().fromBufferAttribute(colors,k));
   return {ids,color:color.multiplyScalar(.25).getStyle(),depth:0}
  });
  this.paint=()=>{
   const w=el.width,h=el.height;
   this.camera.updateMatrixWorld();
   const project=(v:T.Vector3)=>{const p=v.clone().project(this.camera);p.x=(p.x+1)*w/2;p.y=(1-p.y)*h/2;return p};
   const pts=points.map(project);
   c.clearRect(0,0,w,h);
   for(const cell of cells)cell.depth=cell.ids.reduce((s,i)=>s+pts[i].z,0);
   cells.sort((a,b)=>b.depth-a.depth);
   c.lineWidth=.85;
   for(const {ids,color} of cells){
    c.fillStyle=c.strokeStyle=color;c.beginPath();
    for(const i of ids)c.lineTo(pts[i].x,pts[i].y);
    c.closePath();c.fill();c.stroke();
   }
   c.strokeStyle='white';c.lineWidth=2;c.beginPath();
   for(let j=0;j<=rows;j++){const v=pts[j*(cols+1)+cols/2];c.lineTo(v.x,v.y)}
   c.stroke();
   for(const [i,v] of [...zeros.map(t=>this.point(.5,t)),this.cursor.position].entries()){
    const p=project(v);c.beginPath();c.arc(p.x,p.y,i===zeros.length?5:8,0,Math.PI*2);
    c.fillStyle=i===zeros.length?'#ff674b':'#ffff77';c.fill()
   }
   c.font='bold 14px system-ui';c.fillStyle='white';c.textAlign='center';
   for(const [i,label] of ['σ = 0, t = 10','σ = 1','t = 28'].entries()){
    const p=pts[[0,cols,rows*(cols+1)][i]];
    c.fillText(label,Math.max(46,Math.min(w-46,p.x)),p.y+20)
   }
  }
 }
 move(x:number,t:number){this.x=x;this.t=t;this.value.set(magnitude(x,t));this.cursor.position.copy(this.point(x,t));this.draw()}
 reset(){this.camera.position.set(9,8,9).multiplyScalar(Math.max(1.09,1.08/this.camera.aspect));this.control?.target.set(0,1.3,0);this.control?.update();this.draw()}
 ngAfterViewInit(){
  const box=this.box.nativeElement;
  try{this.renderer=new T.WebGLRenderer({antialias:true,alpha:true})}catch{this.failed.set(true)}
  const el=this.renderer?.domElement??document.createElement('canvas');box.append(el);el.style.position='absolute';
  this.renderer?.setClearColor(0x0f172a,0);
  this.control=new OrbitControls(this.camera,el);
  this.control.addEventListener('change',this.draw);
  const cols=this.renderer?50:24,rows=this.renderer?360:144;
  const g=new T.PlaneGeometry(1,1,cols,rows),pos=g.getAttribute('position'),colors=[];
  for(let i=0;i<pos.count;i++){
    const p=this.point(i%(cols+1)/cols,10+18*Math.floor(i/(cols+1))/rows);
    pos.setXYZ(i,p.x,p.y,p.z);
    const stops=[0x263cbb,0xb44991,0xf2634c,0xffac33,0xffec84],v=Math.min(3.99999,p.y),j=Math.floor(v);
    const color=new T.Color(stops[j]).lerp(new T.Color(stops[j+1]),v-j);
    colors.push(color.r,color.g,color.b);
  }
  g.setAttribute('color',new T.Float32BufferAttribute(colors,3));g.computeVertexNormals();
  if(!this.renderer)this.canvasView(el,g,cols,rows);
  const mesh=new T.Mesh(g,new T.MeshStandardMaterial({side:T.DoubleSide,vertexColors:true}));
  this.scene.add(mesh,new T.AmbientLight(0xffffff,1.6));
  const sun=new T.DirectionalLight(0xffffff,2);sun.position.set(3,8,2);this.scene.add(sun);
  const pts=Array.from({length:721},(_,i)=>this.point(.5,10+i/40));
  const line=new T.Line(new T.BufferGeometry().setFromPoints(pts),new T.LineBasicMaterial({color:0xffffff,depthTest:false}));
  line.renderOrder=2;this.scene.add(line);
  for(const z of zeros){
    const pin=new T.Mesh(new T.SphereGeometry(.075),new T.MeshBasicMaterial({color:0xffff77,depthTest:false}));
    pin.position.copy(this.point(.5,z));pin.renderOrder=3;this.scene.add(pin);
  }
  this.cursor.renderOrder=4;this.scene.add(this.cursor);this.move(this.x,this.t);
  const axes=[[-2.5,0,4.5],[2.5,0,4.5],[-2.5,0,-4.5],[-2.5,4,4.5]];
  for(const [i,p] of axes.entries()){
    if(i)this.scene.add(new T.Line(new T.BufferGeometry().setFromPoints([new T.Vector3(...axes[0]),new T.Vector3(...p)]),new T.LineBasicMaterial({color:0x9caec8})));
    const cv=document.createElement('canvas');cv.width=256;cv.height=64;
    const c=cv.getContext('2d')!;c.fillStyle='#fff';c.shadowColor='#0f172a';c.shadowBlur=6;c.font='bold 34px sans-serif';c.textAlign='center';c.fillText(['0, 10','σ = 1','t = 28','|ζ| = 4'][i],128,40);
    const tag=new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(cv),depthTest:false}));
    tag.scale.set(i===2?4:3,i===2?1:.75,1);tag.position.set(p[0]+(i===3 ? 0.95 : 0),p[1]+(i===3 ? 0.25 : -0.3),p[2]);this.scene.add(tag);
  }
  let start=[0,0];
  el.onpointerdown=e=>{start=[e.clientX,e.clientY]};
  el.onclick=e=>{
    if(Math.hypot(start[0]-e.clientX,start[1]-e.clientY)>5)return;
    const ray=new T.Raycaster();
    ray.setFromCamera(new T.Vector2(2*e.offsetX/el.clientWidth-1,1-2*e.offsetY/el.clientHeight),this.camera);
    const p=ray.intersectObject(mesh)[0]?.point;
    if(p)this.move(p.x/5+.5,19-p.z*2);
  };
  let fit=0;
  this.observer=new ResizeObserver(()=>{
    const w=box.clientWidth,h=box.clientHeight;if(!w||!h)return;
    if(this.renderer)this.renderer.setSize(w,h);else{el.width=w;el.height=h}this.camera.aspect=w/h;this.camera.updateProjectionMatrix();
    const scale=Math.max(1.09,1.08/this.camera.aspect);
    if(!fit)this.reset();
    else{
      const target=this.control!.target;
      this.camera.position.sub(target).multiplyScalar(scale/fit).add(target);
      this.control!.update();this.draw()
    }
    fit=scale;
  });this.observer.observe(box);
 }
 ngOnDestroy(){
  cancelAnimationFrame(this.raf);this.observer?.disconnect();this.control?.dispose();
  this.scene.traverse((o:any)=>{o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose()});
  this.renderer?.dispose();this.renderer?.forceContextLoss();
 }
}
