import {signal} from '@angular/core';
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
 remoteStatus=signal('');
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
 private async remoteUrl(){
  const raw=new TextEncoder().encode(this.key);
  const bytes=new Uint8Array(await crypto.subtle.digest('SHA-256',raw));
  return '/codecompass/api/profile?dataset='+Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
 }
 async storeRemote(){
  try{
   const entries=[...this.entries].map(([key,v])=>({scope:JSON.parse(key),...(v.level!==undefined?{level:v.level}:{}),...(v.skills?{skills:v.skills}:{}),...(v.scores?{scores:v.scores}:{})}));
   const r=await fetch(await this.remoteUrl(),{method:'POST',credentials:'same-origin',referrerPolicy:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({entries}),cache:'no-store'});
   if(!r.ok)throw Error('HTTP '+r.status);this.remoteStatus.set('Lernstand sicher am Server gespeichert.');
  }catch(e){this.remoteStatus.set('Speichern fehlgeschlagen: '+String(e))}
 }
 async loadRemote(){
  try{
   const r=await fetch(await this.remoteUrl(),{credentials:'same-origin',cache:'no-store'});
   if(!r.ok)throw Error('HTTP '+r.status);
   const v=await r.json();if(!Array.isArray(v.entries))throw Error('Noch kein gespeicherter Lernstand');
   for(const e of v.entries){
    if(!Array.isArray(e.scope))continue;const key=JSON.stringify(e.scope),entry:Entry={};
    if(Number.isInteger(e.level)&&levels[e.level])entry.level=e.level;
    if(Array.isArray(e.skills))entry.skills=abilities.map((_,i)=>i).filter(i=>e.skills.includes(i));
    if(e.scores&&typeof e.scores==='object')entry.scores=e.scores;
    this.entries.set(key,entry)
   }
   this.save();this.remoteStatus.set('Server-Lernstand in dieses Browserprofil übernommen.');
  }catch(e){this.remoteStatus.set('Laden fehlgeschlagen: '+String(e))}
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

