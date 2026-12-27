import {signal} from '@angular/core';

// The Meet host, never a wire message, supplies the approved link and revocation.
export interface RoomLink {
  room:string;
  ticket:{validation:'hub-link-ticket-accepted-v1';localPeerId:string;remotePeerId:string;
          routeEpoch:number;expiresAtMs:number};
  data:{readonly bufferedAmount:number;sendOpaque(payload:Uint8Array):void};
  receive(callback:(payload:Uint8Array)=>void):()=>void;
  revoked:AbortSignal;
  authorized:()=>boolean;
}
type Job={id:string;text:string};
const codec=new TextEncoder();
const maxBytes=4096;
export class MeetAgent {
  readonly peer=signal('');
  readonly enabled=signal(false);
  readonly offer=signal<Job|null>(null);
  readonly waiting=signal('');
  readonly response=signal('');
  readonly draft=signal('');
  readonly note=signal('');
  private link?:RoomLink;
  private detach?:()=>void;
  private timer?:number;
  private expiry?:number;
  private controller?:AbortController;
  private seen=new Set<string>();
  private last=0;
  constructor(private infer:(text:string,signal:AbortSignal)=>Promise<string>){}
  private valid(link:RoomLink){
    const t=link.ticket;
    return !!link.room && t.validation==='hub-link-ticket-accepted-v1' && !!t.localPeerId &&
      !!t.remotePeerId && t.localPeerId!==t.remotePeerId && Number.isSafeInteger(t.routeEpoch) &&
      Number.isFinite(t.expiresAtMs) && t.expiresAtMs>Date.now() && !link.revoked.aborted && link.authorized();
  }
  attach(link:RoomLink){
    if(!this.valid(link))return false;
    this.close();
    this.link=link;
    this.peer.set(link.room+' · '+link.ticket.remotePeerId);
    const remove=link.receive(bytes=>{if(this.link===link)this.read(link,bytes)});
    const end=()=>this.close();
    link.revoked.addEventListener('abort',end,{once:true});
    this.detach=()=>{remove();link.revoked.removeEventListener('abort',end)};
    this.expiry=window.setTimeout(end,Math.min(2147483647,link.ticket.expiresAtMs-Date.now()));
    return true;
  }
  private send(type:string,id:string,text=''){
    const link=this.link;
    if(!link||!this.enabled()||!this.valid(link)||link.data.bufferedAmount>32768)return false;
    const t=link.ticket;
    const bytes=codec.encode(JSON.stringify({v:'cc-agent-1',room:link.room,epoch:t.routeEpoch,
      from:t.localPeerId,to:t.remotePeerId,type,id,text}));
    if(bytes.length>maxBytes)return false;
    try{link.data.sendOpaque(bytes);return true}catch{return false}
  }
  private read(link:RoomLink,bytes:Uint8Array){
    if(!this.enabled()||!this.valid(link)||bytes.byteLength>maxBytes)return;
    let m;
    try{m=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes))}catch{return}
    const t=link.ticket;
    if(!m||m.v!=='cc-agent-1'||m.room!==link.room||m.epoch!==t.routeEpoch||
       m.from!==t.remotePeerId||m.to!==t.localPeerId||typeof m.id!=='string'||
       !/^[a-f0-9-]{36}$/.test(m.id)||typeof m.text!=='string'||m.text.length>700)return;
    if(m.type==='cancel'&&(m.id===this.offer()?.id||m.id===this.waiting())){
      this.stop(false);return
    }
    if(m.type==='answer'&&m.id===this.waiting()&&m.text.trim()){
      this.response.set(m.text);this.waiting.set('');clearTimeout(this.timer);
      this.note.set('Antwort vom anderen Gerät · ungeprüft');return
    }
    if(m.type!=='ask'||!m.text.trim()||this.offer()||this.waiting()||this.seen.has(m.id)||
       this.seen.size>=100||Date.now()-this.last<1000)return;
    this.last=Date.now();this.seen.add(m.id);
    this.offer.set({id:m.id,text:m.text});this.note.set('Anfrage prüfen');
    this.timer=window.setTimeout(()=>this.stop(),180000);
  }
  ask(text:string){
    if(this.waiting()||this.offer()||!text.trim()||text.length>700)return;
    const id=crypto.randomUUID();
    if(!this.send('ask',id,text)){this.note.set('Verbindung prüfen');return}
    this.response.set('');this.waiting.set(id);this.note.set('Warte auf Freigabe und Antwort');
    this.timer=window.setTimeout(()=>this.stop(),180000);
  }
  review(){
    if(!this.response()||!this.enabled()||this.offer()||this.waiting())return;
    this.offer.set({id:'local',text:'Prüfe diese fremde Aussage kritisch. Nenne fehlende Voraussetzungen: '+this.response().slice(0,600)});
    this.timer=window.setTimeout(()=>this.stop(),180000);
    void this.compute();
  }
  async compute(){
    const job=this.offer(),link=this.link;
    if(!job||!link||!this.valid(link)||this.controller||!this.enabled())return;
    const ctl=this.controller=new AbortController();
    this.note.set('Lokales Modell arbeitet …');
    try{
      const answer=await this.infer(job.text,ctl.signal);
      if(!ctl.signal.aborted&&this.link===link&&this.valid(link)){
        this.draft.set(answer.trim().slice(0,700));this.note.set('Entwurf vor dem Senden prüfen');
      }
    }catch{if(!ctl.signal.aborted)this.note.set('Browser-Qwen oder Adapter prüfen.')}
    finally{if(this.controller===ctl)this.controller=undefined}
  }
  reply(){
    const id=this.offer()?.id;
    if(id==='local'&&this.draft()){
      const feedback=this.draft();
      this.stop(false);this.ask(feedback);return;
    }
    if(id&&this.draft()&&this.send('answer',id,this.draft()))this.stop(false);
  }
  stop(notify=true){
    const id=this.waiting()||this.offer()?.id;
    if(id&&id!=='local'&&notify)this.send('cancel',id);
    clearTimeout(this.timer);this.controller?.abort();this.controller=undefined;
    this.offer.set(null);this.waiting.set('');this.draft.set('');this.note.set('');
  }
  disable(){this.stop();this.enabled.set(false);this.response.set('')}
  close(){
    this.disable();this.detach?.();this.detach=undefined;this.link=undefined;
    clearTimeout(this.expiry);this.seen.clear();this.last=0;this.peer.set('');
  }
}
