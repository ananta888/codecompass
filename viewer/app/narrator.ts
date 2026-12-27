// Network synthesis requires explicit selection for the individual speaker.
import {Fish,fishVoices,Turn} from './fish';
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
 fish=new Fish();
 fishVoices=fishVoices;
 online=signal(false);
 pending=signal(false);
 private request?:AbortController;
 community(){this.disconnect();this.online.set(this.fish.community())}
 connect(input:HTMLInputElement){
  this.disconnect();
  this.online.set(this.fish.connect(input));
  if(!this.online())this.error.set('Bitte einen gültigen OpenRouter-Schlüssel eingeben.')
 }
 disconnect(){this.stop();this.fish.clear();this.online.set(false);this.error.set('')}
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
 private async local(lines:string[],version:number,rate:number,done:()=>void){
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
    else{w.terminate();URL.revokeObjectURL(this.url);this.url='';done()}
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
  this.revision++;this.request?.abort();this.request=undefined;this.pending.set(false);
  this.worker?.terminate();this.worker=undefined;
  this.playing?.stop();this.playing=undefined;
  if(this.url)URL.revokeObjectURL(this.url);this.url='';
  if(this.utterance)this.speech?.cancel();
  this.utterance=undefined;
  this.speaking.set(false);this.enabled.set(false);
 }
 say(text:string,i=this.actor){this.turns([{text,actor:i}])}
 turns(input:Turn[]){
  this.stop();this.error.set('');this.refresh();
  const version=this.revision;
  const queue:Turn[]=[];
  for(let {text,actor} of input){
  text=text.replace(/https?:\/\/\S+/gu,'Weblink').replace(/\[\d+\]/gu,'').replace(/[*_`#]/gu,' ').replaceAll('|ζ|','Betrag von Zeta').replaceAll('≠',' ungleich ').replaceAll('=',' gleich ').replaceAll('→',' folgt ').replaceAll('ζ','Zeta').replaceAll('σ','Sigma').replaceAll('≈',' ungefähr ').replaceAll('½','ein halb');
   text=text.replace(/\s+/gu,' ').trim();
   // Keep each request short. Prefer a full sentence, then a word boundary.
   while(text){
    let size=text.length;
    if(size>1200){
     const chunk=text.slice(0,1200);
     size=Math.max(chunk.lastIndexOf('. '),chunk.lastIndexOf('? '),chunk.lastIndexOf('! '))+1;
     if(size<400)size=chunk.lastIndexOf(' ');
     if(size<1)size=chunk.codePointAt(1199)!>=0xd800&&chunk.codePointAt(1199)!<=0xdbff?1199:1200
    }
    queue.push({actor,text:text.slice(0,size)});text=text.slice(size).trim()
   }
  }
  this.enabled.set(true);
  let browserOnly=!this.online();
  const next=()=>{
   if(version!==this.revision)return;
   this.speaking.set(false);this.playing=undefined;
   const turn=queue.shift();
   if(!turn)return;
   const local=()=>this.browser(turn.text,turn.actor,version,next);
   if(browserOnly){local();return}
   void this.playFish(turn,version,next).catch(reason=>{
    if(version!==this.revision)return;
    browserOnly=true;
    const message=reason instanceof Error&&reason.constructor===Error?reason.message:'Fish Audio nicht erreichbar';
    this.error.set(message+' · Wechsel zur Browserstimme.');
    local()
   })
  };
  next()
 }
 private async playFish(turn:Turn,version:number,next:()=>void){
  const ctl=this.request=new AbortController();
  const timer=setTimeout(()=>ctl.abort(),this.fish.shared?45000:16000);
  this.pending.set(true);
  try{
   if(!this.audio||this.audio.state==='closed')this.audio=new AudioContext();
   const ctx=this.audio;
   const deadline=new Promise<never>((_,reject)=>ctl.signal.addEventListener('abort',()=>reject(Error('Sprachanfrage gestoppt oder zu langsam')),{once:true}));
   await Promise.race([ctx.resume(),deadline]);
   ctl.signal.throwIfAborted();
   const data=await this.fish.synth(turn,this.prefs[turn.actor].rate,ctl.signal);
   const buffer=await Promise.race([ctx.decodeAudioData(data),deadline]);
   if(version!==this.revision)return;
   const source=this.playing=ctx.createBufferSource();
   source.buffer=buffer;source.connect(ctx.destination);source.onended=next;
   source.start();this.speaking.set(true)
  }finally{
   clearTimeout(timer);
   if(version===this.revision){this.pending.set(false);this.request=undefined}
  }
 }
 private browser(text:string,i:number,version:number,done:()=>void){
  const synth=this.speech,pref=this.prefs[i];
  const voice=this.selected(i)??this.voices().find(v=>v.localService);
  const lines=text.replace(/\s+/gu,' ').trim().split(/(?<=[.!?;:])\s+/u).flatMap(sentence=>sentence.match(/.{1,180}(?:\s|$)|.{1,180}/gu)??[]);
  if(pref.id==='robot'){void this.local(lines,version,pref.rate,done);return}
  if(!voice||!synth||typeof SpeechSynthesisUtterance==='undefined'){
   if(this.online()){
    this.error.set('Keine deutsche Browserstimme verfügbar · Offline-Ersatzstimme.');
    void this.local(lines,version,pref.rate,done);return
   }
   this.stop();this.error.set('Keine deutsche Stimme. Bitte unter „Stimmen“ auswählen.');return
  }
  const next=()=>{
   if(version!==this.revision)return;
   const line=lines.shift();
   if(!line){this.speaking.set(false);this.utterance=undefined;done();return}
   const u=new SpeechSynthesisUtterance(line);
   u.lang=voice.lang;u.voice=voice;u.rate=pref.rate;
   u.onend=next;
   u.onerror=()=>{if(version===this.revision){if(this.online()){this.utterance=undefined;this.error.set('Browserstimme ausgefallen · Offline-Ersatzstimme.');void this.local([line,...lines],version,pref.rate,done)}else{this.stop();this.error.set('Vorlesen unterbrochen. Zum erneuten Start auf die Schlange tippen.')}}};
   this.utterance=u;this.speaking.set(true);synth.speak(u)
  };
  next()
 }
}
