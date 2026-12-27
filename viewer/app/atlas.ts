export type Node = {node_id:string,node_type:string,attributes:Record<string,any>};
export type Edge = {source_id:string,target_id:string,relation:string, [k:string]:unknown};
export type Graph = {nodes:Node[],edges:Edge[],source_ref:string,source_kind:string,notice?:string};
export function normalize(raw:any,title:string):Graph {
  if(!Array.isArray(raw?.nodes)||!raw.nodes.length||!Array.isArray(raw.edges??raw.links)) throw Error('Knoten oder Kanten fehlen.');
  const ids=new Set<string>();
  const nodes=raw.nodes.map((n:any)=>{
    const id=String(n.node_id??n.id??'');
    if(!id||ids.has(id)) throw Error('Fehlende oder doppelte Knoten-ID.');
    ids.add(id);
    const a=n.attributes??{},file=String(a.file??n.file??n.path??'');
    return {...n,node_id:id,node_type:String(n.node_type??n.raw_node_type??n.kind??n.type??'unknown'),
      attributes:{...a,name:String(a.name??n.name??n.label??id),file,content:String(a.content??n.content??''),
        domain_id:String(a.domain_id??n.domain_id??n.domain??(file.includes('/')?file.split('/')[0]:'Projekt'))}};
  });
  const edges=(raw.edges??raw.links).map((e:any)=>{
    const source_id=String(e.source_id??e.source),target_id=String(e.target_id??e.target);
    if(!ids.has(source_id)||!ids.has(target_id)) throw Error('Kante ohne gültiges Ziel oder ohne Quelle.');
    return {...e,source_id,target_id,relation:String(e.relation??e.edge_type??e.type??'related')};
  });
  return {...raw,nodes,edges,source_ref:String(raw.source_ref||title),source_kind:String(raw.source_kind||'project')};
}
export class Atlas {
  nodes=new Map<string,Node>();
  domains=new Map<string,Node>();
  adjacent=new Map<string,Edge[]>();
  overview:Graph;
  constructor(readonly raw:Graph){
    for(const n of raw.nodes){
      this.nodes.set(n.node_id,n);
      this.adjacent.set(n.node_id,[]);
      const name=n.attributes['domain_id'];
      if(!this.domains.has(name))this.domains.set(name,{node_id:'domain:'+name,node_type:'domain',attributes:{domain_id:name,name,Anzahl:0,Sätze:0}});
      const a=this.domains.get(name)!.attributes;
      a['Anzahl']++;
      if(n.attributes['Karte'])a['Sätze']++;
    }
    const group=(id:string)=>this.domains.get(this.nodes.get(id)!.attributes['domain_id'])!.node_id;
    const pairs=new Map<string,Edge>();
    for(const e of raw.edges){
      this.adjacent.get(e.source_id)!.push(e);
      if(e.source_id!==e.target_id)this.adjacent.get(e.target_id)!.push(e);
      const source_id=group(e.source_id),target_id=group(e.target_id);
      if(source_id===target_id)continue;
      const key=JSON.stringify([source_id,target_id]);
      const link=pairs.get(key)??{source_id,target_id,relation:'Verbindungen',multiplicity:0};
      link['multiplicity']=Number(link['multiplicity'])+1;
      pairs.set(key,link);
    }
    for(const n of this.domains.values()){
      const a=n.attributes;
      a['content']=a['Anzahl']+' Knoten'+(a['Sätze']?' · '+a['Sätze']+' Lernkarten':'');
    }
    this.overview={...raw,nodes:[...this.domains.values()],edges:[...pairs.values()]};
  }
  subset(nodes:Node[]):Graph{
    const ids=new Set(nodes.map(n=>n.node_id));
    return {...this.raw,nodes,edges:this.raw.edges.filter(e=>ids.has(e.source_id)&&ids.has(e.target_id))};
  }
  around(id:string):Graph{
    const ids=new Set([id]);
    for(const e of this.adjacent.get(id)!) {ids.add(e.source_id);ids.add(e.target_id)}
    return this.subset([...ids].map(i=>this.nodes.get(i)!));
  }
}
