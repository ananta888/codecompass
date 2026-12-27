import type {Node} from './atlas';
export const levels=['Einstieg','Grundlagen','Fortgeschritten I','Fortgeschritten II','Profi'];
const goals=[
 'Erkläre für die 7. Klasse. Nutze ein Alltagsbild und kleine Zahlen.',
 'Definiere Fachwörter, erkläre die Formel und rechne ein Beispiel vor.',
 'Zeige Voraussetzungen, Zwischenschritte und ein Gegenbeispiel zur Umkehrung, falls möglich.',
 'Leite den Schritt mit mathematischer Notation her und ordne die verwendeten Lemmata zu.',
 'Arbeite knapp auf Forschungsniveau. Trenne Quantoren, Hypothesen, Lean-Typen und Beweisabhängigkeiten.'
];
export const abilities=['Begriffe erklären','Notation lesen','Beispiele rechnen','Schlüsse begründen','Lean-Code lesen'];
type Entry={level?:number,skills?:number[],scores?:Record<string,[number,number]>};
export class Learning {
 levels=levels;
 abilities=abilities;
 private entries=new Map<string,Entry>();
 private key:string;
 temporary=false;
 constructor(project:string){
  this.key='cc.learn.1:'+project;
  try{
   const saved=JSON.parse(localStorage.getItem(this.key)||'[]');
   for(const [key,r] of saved){
    if(typeof key!=='string'||!r)continue;
    const e:Entry={};
    if(Number.isInteger(r.level)&&levels[r.level])e.level=r.level;
    if(Array.isArray(r.skills))e.skills=abilities.map((_,i)=>i).filter(i=>r.skills.includes(i));
    if(r.scores&&typeof r.scores==='object')e.scores=r.scores;
    this.entries.set(key,e)
   }
  }catch{this.temporary=true}
 }
 private save(){
  try{localStorage.setItem(this.key,JSON.stringify([...this.entries]));this.temporary=false}
  catch{this.temporary=true}
 }
 scope(n:Node){
  const a=n.attributes;
  const path:string[]=[];
  if(a['scopeDepth']!==0){
   path.push(a['domain_id']);
   if(a['scopeDepth']===2)path.push(a['name']);
   else if(a['file'])path.push(a['file'].split('/').slice(0,-1).join('/')||'Projektwurzel')
  }
  return path
 }
 get(path:string[]):Entry{return this.entries.get(JSON.stringify(path))??{}}
 resolve(path:string[]):{level:number,skills:number[]}{
  const result={level:0,skills:[] as number[]};
  for(let i=0;i<=path.length;i++)Object.assign(result,this.get(path.slice(0,i)));
  return result
 }
 patch(path:string[],change:Entry){
  const val={...this.get(path),...change};
  if(val.level===undefined)delete val.level;
  if(val.skills===undefined)delete val.skills;
  this.entries.set(JSON.stringify(path),val);this.save()
 }
 toggle(path:string[],i:number){
  const s=new Set(this.resolve(path).skills);
  if(s.has(i))s.delete(i);else s.add(i);
  this.patch(path,{skills:[...s]})
 }
 score(path:string[]){
  const s=this.get(path).scores?.[this.resolve(path).level];
  return Array.isArray(s)&&s.length===2?s:[0,0]
 }
 attempt(path:string[],ok:boolean){
  const [yes,total]=this.score(path);
  this.patch(path,{scores:{...this.get(path).scores,[this.resolve(path).level]:[yes+Number(ok),total+1]}})
 }
 prompt(path:string[]){
  const {level,skills}=this.resolve(path);
  return levels[level]+'. '+goals[level]+(skills.length?' Bereits vertraut laut Selbsteinschätzung: '+skills.map(i=>abilities[i]).join(', ')+'.':'')
 }
}
