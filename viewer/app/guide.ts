import {Atlas,Graph,Node} from './atlas';

export interface Branch {
 node:Node;
 children:Branch[];
 count:number;
 cards:number;
 limit:number;
}
export class Guide {
 root:Branch;
 path:Branch[]=[];
 leaf?:Branch;
 batch=5;
 graph!:Graph;
 visible:Branch[]=[];
 get here(){return this.path.at(-1)??this.root}
 get selected(){return this.leaf??this.here}
 get level(){return ['Hauptdomänen','Unterbereiche','Dateien','Einträge'][this.path.length]}
 constructor(private atlas:Atlas){
  let seq=0;
  const branch=(name:string,domain:string,kind:string,file=''):Branch=>{
   let id:string;
   do{id='cc-guide-'+seq++}while(atlas.nodes.has(id));
   return {node:{node_id:id,node_type:kind,attributes:{name,domain_id:domain,file}},children:[],count:0,cards:0,limit:0};
  };
  this.root=branch('Projekt','Projekt','domain');this.root.node.attributes['scopeDepth']=0;
  const groups=new Map<string,Branch>();
  const files=new Set(atlas.raw.nodes.filter(n=>n.node_type!=='file').map(n=>n.attributes['file']).filter(Boolean));
  for(const node of atlas.raw.nodes){
   const a=node.attributes,d=a['domain_id'],f=a['file'];
   if(node.node_type==='file'&&files.has(f))continue;
   const parts=f.split('/'),filename=parts.pop()||'Ohne Datei';
   const folder=parts.join('/')||'Projektwurzel';
   let parent=this.root;
   for(const [key,name,kind] of [[d,d,'domain'],[parts.join('/'),folder,'domain'],[f,filename,'file']]){
    const id=JSON.stringify([parent.node.node_id,key]);
    let row=groups.get(id);
    if(!row){
     row=branch(name,d,kind,kind==='file'?f:'');
     row.node.attributes['scopeDepth']=parent===this.root?1:kind==='file'?3:2;groups.set(id,row);parent.children.push(row);
    }
    row.count++;if(a['Karte'])row.cards++;
    parent=row;
   }
   parent.children.push({node,children:[],count:1,cards:a['Karte']?1:0,limit:0});
  }
  for(const b of [this.root,...groups.values()]){
   if(b.children[0]?.children.length)b.children.sort((x,y)=>x.node.attributes['name'].localeCompare(y.node.attributes['name'],'de'));
   b.node.attributes['content']=b.count+' Einträge · '+b.cards+' Lernkarten. Auswahl: '+b.children.slice(0,5).map(c=>c.node.attributes['name']).join(', ')+(b.children.length>5?' …':'');
  }
  this.refresh();
 }
 resize(n:number){this.batch=n;this.here.limit=n;this.leaf=undefined;this.refresh()}
 more(){this.here.limit+=this.batch;this.refresh()}
 back(depth:number){this.path=this.path.slice(0,depth);this.leaf=undefined;this.refresh()}
 choose(row:Branch){
  if(row.children.length){this.path.push(row);this.leaf=undefined;this.refresh()}
  else this.leaf=row;
 }
 refresh(){
  const p=this.here;
  p.limit=Math.max(p.limit,this.batch);
  this.visible=p.children.slice(0,p.limit);
  const nodes=this.visible.map(r=>r.node);
  const edges=nodes.map(n=>({source_id:p.node.node_id,target_id:n.node_id,relation:'contains'}));
  this.graph={source_ref:this.atlas.raw.source_ref,source_kind:'guide',nodes:[p.node,...nodes],edges};
 }
}
