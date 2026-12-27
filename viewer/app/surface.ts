import {Component,ElementRef,ViewChild,AfterViewInit,OnDestroy,signal} from '@angular/core';
import * as T from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {magnitude,zeros} from './zeta';

@Component({selector:'zeta-layer',standalone:true,template:`
<div class="surface" #box></div>
<section>
<b>ζ(σ + it) · Betrag</b> <button (click)="reset()">Ansicht zurücksetzen</button>
<div style="background:linear-gradient(90deg,#263cbb,#b44991,#f2634c,#ffac33,#ffec84);height:9px;border-radius:6px;margin-top:8px"></div>
<div style="display:flex;justify-content:space-between"><span>0</span><span>1</span><span>2</span><span>3</span><span>4+</span></div>
<p>Die Höhe ist |ζ|. In den tiefsten Tälern erreicht sie null. Die helle Kurve folgt σ = ½. Gelb markiert Nullstellen, Rot deinen Messpunkt. Die Achsen sind unterschiedlich skaliert.</p>
@for(z of zeros; track z; let j=$index){<button (click)="move(.5,z)">Nullstelle {{j+1}}</button>}
<label>Reeller Teil σ <input type="range" min="0" max="1" step=".001" [value]="x" (input)="move(+$any($event.target).value,t)">{{x.toFixed(3)}}</label>
<label>Imaginärteil t <input type="range" min="10" max="28" step=".001" [value]="t" (input)="move(x,+$any($event.target).value)">{{t.toFixed(5)}}</label>
<output> |ζ| ≈ {{value().toPrecision(5)}} </output> · Näherung im Ausschnitt
@if(failed()){<p>WebGL 2 fehlt. Die Zahlenwerte funktionieren weiterhin.</p>}
</section>`,styles:[`
:host{display:flex;flex-direction:column;min-width:0;flex:1;background:#0f172a;color:#ecfeff}
.surface{flex:1;min-height:210px;overflow:hidden;position:relative}
section{padding:10px 16px;font:14px/1.45 system-ui;background:#17263d}p{margin:6px 0}
label{display:flex;gap:8px;align-items:center;margin:5px 0}input{flex:1;width:90px;accent-color:#5eead4}
button{color:white;background:#274460;border:1px solid #51718e;border-radius:6px;padding:5px;margin:2px;cursor:pointer}output{color:#5eead4}
`]})
export class Surface implements AfterViewInit,OnDestroy{
 @ViewChild('box') box!:ElementRef<HTMLElement>;
 zeros=zeros;x=.5;t=zeros[0];value=signal(magnitude(this.x,this.t));failed=signal(false);
 scene=new T.Scene();camera=new T.PerspectiveCamera(42,1,.1,120);
 renderer?:T.WebGLRenderer;control?:OrbitControls;observer?:ResizeObserver;
 cursor=new T.Mesh(new T.SphereGeometry(.115),new T.MeshBasicMaterial({color:0xff674b,depthTest:false}));
 point=(x:number,t:number)=>new T.Vector3((x-.5)*5,magnitude(x,t),(19-t)/2);
 draw=()=>this.renderer?.render(this.scene,this.camera);
 move(x:number,t:number){this.x=x;this.t=t;this.value.set(magnitude(x,t));this.cursor.position.copy(this.point(x,t));this.draw()}
 reset(){this.camera.position.set(9,8,9).multiplyScalar(Math.max(1,.79/this.camera.aspect));this.control?.target.set(0,1.3,0);this.control?.update();this.draw()}
 ngAfterViewInit(){
  const box=this.box.nativeElement;
  try{this.renderer=new T.WebGLRenderer({antialias:true})}catch{this.failed.set(true);return}
  const el=this.renderer.domElement;box.append(el);el.style.position='absolute';
  this.renderer.setClearColor(0x0f172a);
  this.control=new OrbitControls(this.camera,el);
  this.control.addEventListener('change',this.draw);
  const g=new T.PlaneGeometry(1,1,50,360),pos=g.getAttribute('position'),colors=[];
  for(let i=0;i<pos.count;i++){
    const p=this.point(i%51/50,10+Math.floor(i/51)/20);
    pos.setXYZ(i,p.x,p.y,p.z);
    const stops=[0x263cbb,0xb44991,0xf2634c,0xffac33,0xffec84],v=Math.min(3.99999,p.y),j=Math.floor(v);
    const color=new T.Color(stops[j]).lerp(new T.Color(stops[j+1]),v-j);
    colors.push(color.r,color.g,color.b);
  }
  g.setAttribute('color',new T.Float32BufferAttribute(colors,3));g.computeVertexNormals();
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
    const c=cv.getContext('2d')!;c.fillStyle='#fff';c.font='bold 34px sans-serif';c.textAlign='center';c.fillText(['0, 10','σ = 1','t = 28','|ζ| = 4'][i],128,40);
    const tag=new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(cv),depthTest:false}));
    tag.scale.set(2,.5,1);tag.position.set(p[0],p[1]+(i===3?.25:-.3),p[2]);this.scene.add(tag);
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
  this.observer=new ResizeObserver(()=>{
    const w=box.clientWidth,h=box.clientHeight;if(!w||!h)return;
    this.renderer!.setSize(w,h);this.camera.aspect=w/h;this.camera.updateProjectionMatrix();this.reset()
  });this.observer.observe(box);
 }
 ngOnDestroy(){
  this.observer?.disconnect();this.control?.dispose();
  this.scene.traverse((o:any)=>{o.geometry?.dispose();o.material?.map?.dispose();o.material?.dispose()});
  this.renderer?.dispose();this.renderer?.forceContextLoss();
 }
}
