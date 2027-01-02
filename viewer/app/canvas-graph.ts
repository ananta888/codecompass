import {Component,Input,Output,EventEmitter,ElementRef,ViewChild} from '@angular/core';
import {Vector3,PerspectiveCamera,Box3} from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RenderGraph,RenderNodeStyle,RenderEdgeStyle} from './render-graph.models';

// Software projection for browsers where WebGL 2 cannot create a context.
@Component({standalone:true,selector:'cc-canvas-graph',template:'<canvas #screen aria-label="Projektkarte in 3D"></canvas>',
 styles:[':host{position:absolute;inset:0;background:#0f172a}canvas{width:100%;height:100%;display:block;touch-action:none}']})
export class CanvasGraph {
 @Input() graph:RenderGraph|null=null;
 @Input() selected?:string;
 @Input() edge?:string;
 @Input() styles:Readonly<Record<string,RenderNodeStyle>>={};
 @Input() links:Readonly<Record<string,RenderEdgeStyle>>={};
 @Output() pick=new EventEmitter<string>();
 @Output() follow=new EventEmitter<string>();
 @Output() clear=new EventEmitter<void>();
 @ViewChild('screen') screen!:ElementRef<HTMLCanvasElement>;
 camera=new PerspectiveCamera(45,1,.01,100);
 control?:OrbitControls;
 observer?:ResizeObserver;
 labelObserver?:MutationObserver;
 points:Vector3[]=[];
 hit:(x:number,y:number)=>void=()=>{};
 frame=0;
 ngOnChanges(){
  const nodes=this.graph?.nodes??[];
  this.points=nodes.map(({position:p},i)=>{
   if(p)return new Vector3(p.x,p.y,p.z);
   const v=1-(2*i+1)/nodes.length,r=Math.sqrt(1-v*v);
   return new Vector3(r*Math.cos(i*2.4),v,r*Math.sin(i*2.4));
  });
  const center=new Box3().setFromPoints(this.points).getCenter(new Vector3());
  let radius=.001;
  for(const p of this.points)radius=Math.max(radius,p.sub(center).length());
  for(const p of this.points)p.divideScalar(radius);
  this.schedule();
 }
 ngAfterViewInit(){
  const el=this.screen.nativeElement;
  this.camera.position.set(.35,1.5,3.8);
  this.control=new OrbitControls(this.camera,el);
  this.control.minDistance=1.1;this.control.maxDistance=18;
  this.control.addEventListener('change',this.schedule);
  let start=[0,0];
  el.onpointerdown=e=>{start=[e.clientX,e.clientY]};
  el.onclick=e=>{if(Math.hypot(start[0]-e.clientX,start[1]-e.clientY)<6)this.hit(e.offsetX,e.offsetY)};
  const main=el.closest('main');
  if(main){this.labelObserver=new MutationObserver(this.schedule);this.labelObserver.observe(main,{attributes:true,attributeFilter:['class']})}
  this.observer=new ResizeObserver(this.schedule);this.observer.observe(el);
 }
 schedule=()=>{if(!this.frame)this.frame=requestAnimationFrame(()=>{this.frame=0;this.draw()})};
 draw(){
  const el=this.screen?.nativeElement,g=this.graph;
  if(!el||!g||!el.clientWidth||!el.clientHeight)return;
  const w=el.clientWidth,h=el.clientHeight,k=Math.min(2,window.devicePixelRatio);
  el.width=w*k;el.height=h*k;
  const c=el.getContext('2d')!;c.scale(k,k);
  this.camera.aspect=w/h;
  this.camera.fov=2*Math.atan(.414/Math.min(1,w/h))*180/Math.PI;
  this.camera.updateProjectionMatrix();this.camera.updateMatrixWorld();
  const nodes=this.points.map((v,i)=>{
   const p=v.clone().project(this.camera);
   return {x:(1+p.x)*w/2,y:(1-p.y)*h/2,z:p.z,node:g.nodes[i]};
  });
  const index=new Map(nodes.map(n=>[n.node.id,n]));
  const dense=g.edges.length>2000;
  const segments:{x:number,y:number,u:number,v:number,id:string}[]=[];
  c.lineWidth=1;
  for(const e of g.edges){
   const a=index.get(e.sourceId),b=index.get(e.targetId);
   if(!a||!b||a.z>1||b.z>1)continue;
   const active=this.edge===e.id||this.selected===e.sourceId||this.selected===e.targetId;
   c.strokeStyle=active?'#ffcd70':this.links[e.id]?.color??'#9fb9d7';
   c.globalAlpha=active?1:dense ? 0.06 : 0.48;
   if(!dense)c.setLineDash(e.kind==='references'?[5,4]:[]);
   c.beginPath();c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);c.stroke();
   if(!dense)segments.push({x:a.x,y:a.y,u:b.x-a.x,v:b.y-a.y,id:e.id});
  }
  c.setLineDash([]);c.globalAlpha=1;
  nodes.sort((a,b)=>b.z-a.z);
  const boxes:{x:number,y:number,w:number,id:string}[]=[];
  for(const {node,x,y,z} of nodes){
   if(z>1||z< -1)continue;
   const active=node.id===this.selected;
   c.fillStyle=active?'#ffbd50':this.styles[node.id]?.color??'#51c8bf';
   c.beginPath();c.arc(x,y,active?12:dense?2:nodes.length>50?5:10,0,Math.PI*2);c.fill();
   if(!active&&(nodes.length>16||this.selected))continue;
   if(el.closest('.hideLabels'))continue;
   c.font='600 16px system-ui';c.textAlign='center';
   const label=node.label.length>26?node.label.slice(0,24)+'…':node.label;
   const width=Math.min(w-6,16+c.measureText(label).width),left=Math.max(3,Math.min(w-width-3,x-width/2));
   let top=Math.min(h-35,y+15);
   for(let j=0;j<20;j++){
    const t=top+(j%2?-1:1)*Math.ceil(j/2)*36;
    if(t>=0&&t+33<h&&!boxes.some(b=>left<b.x+b.w&&left+width>b.x&&Math.abs(t-b.y)<34)){top=t;break}
   }
   boxes.push({x:left,y:top,w:width,id:node.id});
   c.strokeStyle='#ffe0a2';c.beginPath();c.moveTo(x,y);c.lineTo(left+width/2,top+16);c.stroke();
   c.fillStyle='#061627ef';c.beginPath();c.roundRect(left,top,width,32,8);c.fill();
   c.fillStyle='#d9faff';c.fillText(label,left+width/2,top+22,width-12);
  }
  this.hit=(x,y)=>{
   const box=boxes.find(b=>x>=b.x&&x<=b.x+b.w&&y>=b.y&&y<=b.y+32);
   if(box)return this.pick.emit(box.id);
   let best=16,id='';
   for(const p of nodes){const d=Math.hypot(x-p.x,y-p.y);if(d<best){best=d;id=p.node.id}}
   if(id)return this.pick.emit(id);
   for(const s of segments){
    const t=Math.max(0,Math.min(1,((x-s.x)*s.u+(y-s.y)*s.v)/(s.u*s.u+s.v*s.v||1)));
    if(Math.hypot(x-s.x-s.u*t,y-s.y-s.v*t)<4)return this.follow.emit(s.id);
   }
   this.clear.emit();
  };
 }
 ngOnDestroy(){cancelAnimationFrame(this.frame);this.control?.dispose();this.observer?.disconnect();this.labelObserver?.disconnect()}
}
