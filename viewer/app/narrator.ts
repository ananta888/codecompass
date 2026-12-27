// Network synthesis requires explicit selection for the individual speaker.
import {binary} from './runner';
import {signal} from '@angular/core';
export class Narrator {
 enabled=signal(false);
 speaking=signal(false);
 error=signal('');
 private revision=0;
 private speech=typeof window.speechSynthesis==='undefined'?null:window.speechSynthesis;
 private utterance?:SpeechSynthesisUtterance;
 private audio?:AudioContext;
 private worker?:Worker;
 private playing?:AudioBufferSourceNode;
 private url='';
 actor=0;
 voices=signal<SpeechSynthesisVoice[]>([]);
 prefs=[0,1,2].map(i=>{
  try{
   const v=JSON.parse(localStorage.getItem('cc.voice.2.'+i)||'{}');
   return {id:typeof v.id==='string'?v.id:'',rate:v.rate>=.7&&v.rate<=1.3?Number(v.rate):[.96,1,.92][i]}
  }catch{return {id:'',rate:1}}
 });
 constructor(){
  this.refresh();
  this.speech?.addEventListener?.('voiceschanged',()=>this.refresh())
 }
 refresh(){
  this.voices.set((this.speech?.getVoices()||[]).filter(v=>/^de(-|_|$)/i.test(v.lang))
   .sort((a,b)=>this.rank(b)-this.rank(a)))
 }
 private rank(v:SpeechSynthesisVoice){
  return 20*Number(v.localService)+6*Number(/neural|natural|premium|enhanced|hochwertig/i.test(v.name))+Number(!!v.default)-8*Number(/espeak|mbrola|compact/i.test(v.name))
 }
 id(v:SpeechSynthesisVoice){return JSON.stringify([v.localService,v.voiceURI,v.name,v.lang])}
 selected(i:number){
  const id=this.prefs[i].id;
  return id?this.voices().find(v=>this.id(v)===id):this.voices().find(v=>v.localService)
 }
 set(i:number,id:string,rate:number){
  this.stop();this.error.set('');
  this.prefs[i]={id,rate};
  try{localStorage.setItem('cc.voice.2.'+i,JSON.stringify(this.prefs[i]))}catch{this.error.set('Einstellung gilt nur für diesen Tab.')}
 }
 private async local(lines:string[],version:number,rate:number){
  const failed=()=>{if(version===this.revision){this.stop();this.error.set('Vorlesen fehlgeschlagen. Tippe zum erneuten Start auf die Figur.')}};
  try{
   this.audio??=new AudioContext();
   const ctx=this.audio;
   await ctx.resume();
   const script=await binary('speech');
   if(version!==this.revision)return;
   this.url=URL.createObjectURL(new Blob([script],{type:'text/javascript'}));
   const w=this.worker=new Worker(this.url);
   w.onerror=failed;
   const next=()=>{
    if(version!==this.revision)return;
    const line=lines.shift();
    if(line)w.postMessage(line);
    else{w.terminate();URL.revokeObjectURL(this.url);this.url='';this.speaking.set(false)}
   };
   w.onmessage=async e=>{
    try{
     const buffer=await ctx.decodeAudioData(e.data);
     if(version!==this.revision)return;
     const source=this.playing=ctx.createBufferSource();
     source.playbackRate.value=rate;source.buffer=buffer;source.connect(ctx.destination);source.onended=next;source.start();this.speaking.set(true)
    }catch{failed()}
   };
   next()
  }catch{failed()}
 }
 stop(){
  this.revision++;
  this.worker?.terminate();this.worker=undefined;
  this.playing?.stop();this.playing=undefined;
  if(this.url)URL.revokeObjectURL(this.url);this.url='';
  if(this.utterance)this.speech?.cancel();
  this.utterance=undefined;
  this.speaking.set(false);this.enabled.set(false);
 }
 say(text:string,i=this.actor){
  this.stop();this.error.set('');
  const synth=this.speech;
  this.refresh();const voice=this.selected(i),pref=this.prefs[i];
  text=text.replace(/https?:\/\/\S+/gu,'Weblink').replace(/\[\d+\]/gu,'').replace(/[*_`#]/gu,' ').replaceAll('|ζ|','Betrag von Zeta').replaceAll('≠',' ungleich ').replaceAll('=',' gleich ').replaceAll('→',' folgt ').replaceAll('ζ','Zeta').replaceAll('σ','Sigma').replaceAll('≈',' ungefähr ').replaceAll('½','ein halb');
  const lines=text.replace(/\s+/gu,' ').trim().split(/(?<=[.!?;:])\s+/u).flatMap(sentence=>sentence.match(/.{1,180}(?:\s|$)|.{1,180}/gu)??[]);
  const version=this.revision;
  this.enabled.set(true);
  if(pref.id==='robot'){void this.local(lines,version,pref.rate);return}
  if(!voice||!synth||typeof SpeechSynthesisUtterance==='undefined'){
   this.stop();this.error.set('Keine passende Stimme. Öffne „Stimmen“ und wähle eine deutsche Stimme.');return
  }
  const next=()=>{
   if(version!==this.revision)return;
   const line=lines.shift();
   if(!line){this.speaking.set(false);this.utterance=undefined;return}
   const u=new SpeechSynthesisUtterance(line);
   u.lang=voice.lang;u.voice=voice;u.rate=pref.rate;
   u.onend=next;
   u.onerror=()=>{if(version===this.revision){this.stop();this.error.set('Vorlesen unterbrochen. Zum erneuten Start auf die Schlange tippen.')}};
   this.utterance=u;this.speaking.set(true);synth.speak(u)
  };
  next()
 }
}
