// Prefer a device voice. Never send text to a remote speech endpoint.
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
 private async local(lines:string[],version:number){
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
     source.buffer=buffer;source.connect(ctx.destination);source.onended=next;source.start();this.speaking.set(true)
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
 say(text:string){
  this.stop();this.error.set('');
  const synth=this.speech;
  const voice=synth?.getVoices().find(v=>v.localService&&/^de(-|_|$)/i.test(v.lang));
  text=text.replaceAll('ζ','Zeta').replaceAll('σ','Sigma').replaceAll('≈',' ungefähr ').replaceAll('½','ein halb');
  const lines=text.match(/.{1,150}(?:\s|$)|.{1,150}/gu)??[];
  const version=this.revision;
  this.enabled.set(true);
  if(!voice||!synth||typeof SpeechSynthesisUtterance==='undefined'){void this.local(lines,version);return}
  const next=()=>{
   if(version!==this.revision)return;
   const line=lines.shift();
   if(!line){this.speaking.set(false);this.utterance=undefined;return}
   const u=new SpeechSynthesisUtterance(line);
   u.lang=voice.lang;u.voice=voice;u.rate=.94;
   u.onend=next;
   u.onerror=()=>{if(version===this.revision){this.stop();this.error.set('Vorlesen unterbrochen. Zum erneuten Start auf die Schlange tippen.')}};
   this.utterance=u;this.speaking.set(true);synth.speak(u)
  };
  next()
 }
}
