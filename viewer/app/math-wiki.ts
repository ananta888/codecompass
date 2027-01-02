// No browser dependency: the benchmark and viewer share the same retrieval code.
export type Section={heading:string,text:string};
export type Article={
 title:string; revision:string; url:string; license:string; attribution:string;
 links:string[]; categories:string[]; sections:Section[]
};
export type Hit={article:Article,section:Section,via:string,score:number};
const stop=new Set(('der die das den dem des ein eine einer eines einem einen und oder ist sind dass sich aus als von mir wir was wie warum weshalb welche welcher welches dieser diese dieses hier auch nur kann für mit zum zur auf bitte erklar erklare erkläre erkläre erklärung satz beweis schritt gilt wird bei durch nicht hat alle habe the and for with where theorem lemma forall def lean eq mul add sub map real').split(' '));
// Development tuning on Lean examples. Do not treat those questions as held-out.
const alias:Record<string,string>={
 zetafunktion:'riemannsche zeta funktion',riemann:'riemannsche',hypothesis:'vermutung',grh:'riemannsche vermutung',
 nullstellen:'nullstelle',zero:'nullstelle',zeros:'nullstelle',primes:'primzahl',prime:'primzahl',primzahlen:'primzahl',
 product:'produkt',eulerproduct:'euler produkt',sum:'summe',series:'reihe',converges:'konvergenz',continuous:'stetigkeit',
 polynomial:'polynom',polynome:'polynom',monomial:'monom',monome:'monom',coeff:'koeffizient',koeffizienten:'koeffizient',
 normed:'norm',measure:'maß',complex:'komplexe zahl',padic:'adische zahl',group:'gruppe',field:'körper',
 bijective:'bijektion',injective:'injektivität',surjective:'surjektivität',function:'funktion',analytic:'analytische funktion',
 derivative:'ableitung',fourier:'fourier transformation',integrable:'integral',ideal:'ideal',roots:'wurzel',matrix:'matrix'
};
function tokens(input:string,expand=false){
 if(expand)input=input.replace(/l[_ -]?function/gi,' Dirichletsche Funktion ')
  .replace(/prime[_ -]?error/gi,' Primzahlsatz ')
  .replace(/lambda[_ -]?sum/gi,' Mangoldt Funktion ');
 const terms=input.replaceAll('ζ',' zeta ').replace(/([a-zäöü])([A-ZÄÖÜ])/g,'$1 $2').toLowerCase().normalize('NFC').match(/[\p{L}\p{N}]+/gu)??[];
 const out=new Set<string>();
 for(const t of terms){
  if(t.length<3||stop.has(t))continue;
  out.add(t);
  if(expand&&Object.hasOwn(alias,t))for(const s of alias[t].split(' '))out.add(s);
 }
 return out
}
export function rankTitles(titles:Iterable<string>,question:string,context:string){
 const q=tokens(question,true),ctx=tokens(context.slice(0,600),true);
 const scored:[string,number][]=[];
 for(const title of titles){
  const words=tokens(title);
  let score=0;
  for(const w of words)score+=q.has(w)?4:ctx.has(w)?1:0;
  if(score)scored.push([title,score/Math.sqrt(words.size)])
 }
 return scored.sort((a,b)=>b[1]-a[1]).map(([t])=>t)
}
function validStrings(a:unknown):a is string[]{
 return Array.isArray(a)&&a.every(s=>typeof s==='string'&&s.length<512)
}
export class WikiIndex{
 articles=new Map<string,Article>();
 private inbound=new Map<string,Set<string>>();
 private postings=new Map<string,Map<number,number>>();
 private sections:{article:Article,section:Section}[]=[];
 constructor(shards:unknown[]){
  for(const shard of shards){
   const pack=shard as {version:number,articles:Article[]};
   if(pack?.version!==1||!Array.isArray(pack.articles))throw Error('Kein Wikipedia-Paket der Version 1.');
   for(const a of pack.articles){
    if(!a||typeof a.title!=='string'||!a.title.trim()||a.title.length>512||
       typeof a.revision!=='string'||!/^\d{1,20}$/.test(a.revision)||
       a.url!=='https://de.wikipedia.org/w/index.php?oldid='+a.revision||
       !a.attribution||typeof a.attribution!=='string'||typeof a.license!=='string'||!a.license.startsWith('CC BY-SA')||
       !validStrings(a.links)||!validStrings(a.categories)||!Array.isArray(a.sections)||!a.sections.length||
       !a.sections.every(s=>typeof s?.heading==='string'&&typeof s.text==='string'&&!!s.text.trim()))
     throw Error('Artikel oder Wikipedia-Herkunft ungültig.');
    if(this.articles.has(a.title))throw Error('Artikel doppelt. Bitte nur eine Ausgabe auswählen.');
    this.articles.set(a.title,a)
   }
  }
  for(const a of this.articles.values()){
   const words=tokens(a.title);
   for(const section of a.sections){
    const n=this.sections.push({article:a,section})-1;
    const index=(terms:Set<string>,value:number)=>{
     for(const t of terms){
      let entries=this.postings.get(t);
      if(!entries){entries=new Map();this.postings.set(t,entries)}
      entries.set(n,value)
     }
    };
    index(tokens(section.text),1);
    index(tokens(section.heading),3);
    index(words,8)
   }
   for(const link of a.links){
    let refs=this.inbound.get(link);
    if(!refs){refs=new Set();this.inbound.set(link,refs)}
    refs.add(a.title)
   }
  }
 }
 neighbors(a:Article){
  return [...new Set([...a.links,...(this.inbound.get(a.title)||[])])].filter(t=>t!==a.title)
 }
 search(question:string,context='',limit=5):Hit[]{
  const weights=new Map<number,number>();
  const q=tokens(question,true),ctx=tokens(context.slice(0,600),true);
  for(const term of new Set([...q,...ctx])){
   const rows=this.postings.get(term);
   if(!rows)continue;
   const weight=(q.has(term)?1:.28)*(1+Math.log((1+this.sections.length)/(1+rows.size)));
   for(const [id,value] of rows)weights.set(id,(weights.get(id)||0)+value*weight)
  }
  const scores=new Map<string,Hit>();
  for(const [id,score] of weights){
   const row=this.sections[id],key=row.article.title;
   if((scores.get(key)?.score||0)<score)scores.set(key,{...row,score,via:''})
  }
  // Propagate strongest paragraph evidence over one explicit article edge.
  const seeds=[...scores.values()].sort((a,b)=>b.score-a.score).slice(0,4).map(h=>({...h}));
  const linked=new Set<string>();
  for(const seed of seeds){
   for(const title of this.neighbors(seed.article)){
    const article=this.articles.get(title);
    if(!article||linked.has(title))continue;
    linked.add(title);
    const old=scores.get(title);
    const bonus=seed.score*(seed.article.links.includes(title) ? 0.23 : 0.14);
    scores.set(title,{article,section:old?.section??article.sections[0],score:(old?.score||0)+bonus,via:seed.article.title})
   }
  }
  if(!/symbol|big[_ -]?o|asymptot|\bO\(/i.test(question+' '+context))scores.delete('Landau-Symbole');
  return [...scores.values()].sort((a,b)=>b.score-a.score).slice(0,limit)
 }
 prompt(hits:Hit[],first=1,budget=240){
  const size=Math.floor(budget/Math.max(hits.length,1));
  return hits.map((h,i)=>{
   const head='[W'+(first+i)+'] Wikipedia · '+h.article.title.slice(0,Math.floor(size/3))+' — ';
   return head+h.section.text.slice(0,Math.max(0,size-head.length-1))
  }).join('\n')
 }
}
