import {Atlas,Node} from './atlas';
import {Guide,Branch} from './guide';
import type {GraphNode} from './graph.model';
type Hit={item:Node,relation:string};
export class Inspector{
 topic!:Node;
 context!:GraphNode;
 stack:string[]=[];
 results:Hit[]=[];
 all:Hit[]=[];
 chosen:Node[]=[];
 count=10;
 query='';
 keywords:string[]=[];
 link='';
 filter='all';
 constructor(public atlas:Atlas,private guide:Guide){}
 private group(id:string){
  const visit=(b:Branch):Branch|undefined=>{
   if(b.node.node_id===id)return b;
   for(const c of b.children)if(c.children.length){const match=visit(c);if(match)return match}
   return undefined
  };
  return visit(this.guide.root);
 }
 open(id:string,save=true){
  const raw=this.atlas.nodes.get(id);
  const group=raw?undefined:this.group(id);
  const topic=raw??group?.node??this.guide.root.node;
  if(save&&this.topic&&topic!==this.topic)this.stack.push(this.topic.node_id);
  this.topic=topic;this.chosen=[];this.query='';this.keywords=[];this.filter='all';
  const a=topic.attributes;
  this.context={id:topic.node_id,label:a['name'],domainId:a['domain_id'],kind:'unknown' as GraphNode['kind'],file:a['file']||'',content:a['content']||'',metadata:a,recordId:''};
  this.all=group?group.children.map(x=>({item:x.node,relation:'enthält'})):(this.atlas.adjacent.get(topic.node_id)??[]).map(e=>{
   const out=e.source_id===id;
   return {item:this.atlas.nodes.get(out?e.target_id:e.source_id)!,relation:(out?'→ ':'← ')+e.relation}
  });
  this.search('');
  const hash='#analysis?node='+encodeURIComponent(topic.node_id);
  this.link=location.origin+location.pathname+location.search+hash;
  try{window.history.replaceState(null,'',location.pathname+location.search+hash)}catch{}
  document.querySelector('.inspect')?.scrollTo(0,0);
  document.querySelector('.gv-detail')?.scrollTo(0,0)
 }
 back(){const id=this.stack.pop();if(id)this.open(id,false)}
 search(q:string){
  this.query=q;this.count=10;
  const term=q.trim().toLowerCase();
  const matches=(n:Node)=>!term||[n.attributes['name'],n.attributes['file'],n.attributes['content'],n.attributes['Lean']].some(v=>String(v||'').toLowerCase().includes(term));
  if(this.filter==='corpus'){
   this.results=this.atlas.raw.nodes.filter(n=>!!n.attributes['Karte']&&matches(n)&&n!==this.topic)
    .map(item=>({item,relation:'Karte '+item.attributes['Karte']}));
   return
  }
  this.results=this.all.filter(h=>(this.filter==='all'||h.relation.startsWith(this.filter))&&matches(h.item))
 }
 suggest(question:string){
  const skip=new Set('eine einen einer eines einem diese dieser warum kurze kurzer satz bitte erkläre welche dieses wird'.split(' '));
  const terms=[...new Set(question.toLowerCase().match(/[\p{L}\p{N}_]{4,}/gu)??[])].filter(t=>!skip.has(t));
  this.keywords=terms;
  const nearby=new Set(this.all.map(h=>h.item));
  const candidates=new Set([...nearby,...this.atlas.raw.nodes.filter(n=>n.attributes['Karte'])]);
  const ranked=[...candidates].filter(n=>n!==this.topic).map(n=>{
   const name=String(n.attributes['name']).toLowerCase(),body=String(n.attributes['content']).toLowerCase();
   let score=nearby.has(n)?3:0;
   const words=new Set((name+' '+body).split(/[^\p{L}\p{N}]+/u));
   for(const t of terms){
    if(name===t)score+=30;
    if(words.has(t))score+=9;
    else if(words.has(t+'n')||words.has(t+'en'))score+=4;
    if(body.includes('eine '+t+' ist ')||body.includes('ein '+t+' ist '))score+=14;
   }
   return {n,score}
  }).filter(x=>x.score>0).sort((a,b)=>b.score-a.score);
  for(const {n} of ranked){
   if(this.chosen.length>=3)break;
   if(!this.chosen.includes(n))this.chosen.push(n)
  }
 }
 toggle(n:Node){
  const i=this.chosen.indexOf(n);
  if(i>=0)this.chosen.splice(i,1);else if(this.chosen.length<3)this.chosen.push(n)
 }
 text(n:Node){return [n.attributes['name'],n.attributes['file'],n.attributes['content'],n.attributes['Lean']].filter(Boolean).join(' ')}
 get refs(){return this.chosen.map(n=>({label:String(n.attributes['name']),id:n.node_id}))}
 get evidence(){return this.chosen.map(n=>{
  const text=this.text(n),body=String(n.attributes['content']||'');
  const term=this.keywords.find(t=>body.toLowerCase().includes(t))||this.query.trim().toLowerCase();
  const pos=term?body.toLowerCase().indexOf(term):-1;
  return pos>0?n.attributes['name']+' · …'+body.slice(Math.max(0,pos-30)):text
 })}
 get source(){
  const url=String(this.topic.attributes['url']||'');
  return /^https:\/\/github\.com\//.test(url)?url:''
 }
}
