import {signal} from '@angular/core';

// The Meet host, never a wire message, supplies the approved link and revocation.
export interface HubRoomLink {
  room:string;
  ticket:{validation:'hub-link-ticket-accepted-v1';localPeerId:string;remotePeerId:string;
          routeEpoch:number;expiresAtMs:number};
  data:{readonly bufferedAmount:number;sendOpaque(payload:Uint8Array):void|boolean|Promise<boolean>};
  receive(callback:(payload:Uint8Array)=>void):()=>void;
  revoked:AbortSignal;
  authorized:()=>boolean;
}
export interface PairRoomLink {
  room:string;
  membership:{validation:'meet-overlay-membership-v1';localPeerId:string;remotePeerId:string;
    membershipEpoch:number;routeEpoch:number;expiresAtMs:number};
  data:HubRoomLink['data'];receive:HubRoomLink['receive'];revoked:AbortSignal;authorized:()=>boolean;
  onStopping?:(stop:()=>void)=>()=>void;
}
export type RoomLink=HubRoomLink|PairRoomLink;
const isPair=(link:RoomLink):link is PairRoomLink=>'membership' in link;
const uuid=(s:unknown):s is string=>typeof s==='string'&&/^[a-f0-9-]{36}$/.test(s);
const peerId=(s:unknown):s is string=>typeof s==='string'&&/^[a-f0-9]{16}$/.test(s);
type Wire={v:string;room:string;epoch:number;from:string;to:string;type:string;id:string;text:string;
  membershipEpoch?:number;senderConsent?:string;recipientConsent?:string;execution?:Execution};
export type Execution={backend:'browser-qwen';model:string;warm:boolean;elapsedMs:number};
type Answer=string|{text:string;execution:Execution};
function checkedExecution(v:unknown):Execution|undefined{
  const x=v as Execution;
  if(!x||typeof x!=='object'||Object.keys(x).length!==4||x.backend!=='browser-qwen'||typeof x.model!=='string'||
    !x.model||x.model.length>80||typeof x.warm!=='boolean'||!Number.isSafeInteger(x.elapsedMs)||x.elapsedMs<0||x.elapsedMs>180000)return;
  return {backend:x.backend,model:x.model,warm:x.warm,elapsedMs:x.elapsedMs}
}
type Job={id:string;text:string};
const codec=new TextEncoder();
const maxBytes=4096;
export class MeetAgent {
  readonly peer=signal('');
  readonly enabled=signal(false);
  readonly participating=signal(false);
  readonly pairMode=signal(false);
  readonly offer=signal<Job|null>(null);
  readonly waiting=signal('');
  readonly response=signal('');
  readonly execution=signal<Execution|undefined>(undefined);
  readonly draft=signal('');
  readonly draftExecution=signal<Execution|undefined>(undefined);
  readonly note=signal('');
  readonly sending=signal(false);
  private link?:RoomLink;
  private detach?:()=>void;
  private timer?:number;
  private expiry?:number;
  private helloTimer?:number;
  private controller?:AbortController;
  private seen=new Set<string>();
  private last=0;
  private ownConsent='';
  private remoteConsent='';
  private acked='';
  private oldConsent=new Set<string>();
  constructor(private infer:(text:string,signal:AbortSignal)=>Promise<Answer>){}
  private valid(link:RoomLink){
    const t=isPair(link)?link.membership:link.ticket;
    if(!link.room||!t||!t.localPeerId||!t.remotePeerId||t.localPeerId===t.remotePeerId||
       !Number.isSafeInteger(t.routeEpoch)||t.routeEpoch<1||!Number.isFinite(t.expiresAtMs)||
       t.expiresAtMs<=Date.now()||link.revoked.aborted)return false;
    if(isPair(link)&& (link.membership.validation!=='meet-overlay-membership-v1'||
       !/^[a-z0-9-]{1,128}$/.test(link.room)||!peerId(t.localPeerId)||!peerId(t.remotePeerId)||
       !Number.isSafeInteger(link.membership.membershipEpoch)||link.membership.membershipEpoch<1))return false;
    if(!isPair(link)&&link.ticket.validation!=='hub-link-ticket-accepted-v1')return false;
    try{return link.authorized()===true}catch{return false}
  }
  attach(link:RoomLink){
    if(!this.valid(link))return false;
    this.close();this.link=link;
    const t=isPair(link)?link.membership:link.ticket;
    this.pairMode.set(isPair(link));
    this.peer.set(link.room+' · '+t.remotePeerId);
    const remove=link.receive(bytes=>{if(this.link===link)this.read(link,bytes)});
    const end=()=>this.close();
    const disconnect=isPair(link)?link.onStopping?.(()=>this.disable()):undefined;
    link.revoked.addEventListener('abort',end,{once:true});
    this.detach=()=>{remove();disconnect?.();link.revoked.removeEventListener('abort',end)};
    this.expiry=window.setTimeout(end,Math.min(2147483647,t.expiresAtMs-Date.now()));
    return true;
  }
  enable(){
    const link=this.link;
    if(!link||!this.valid(link)||this.enabled())return;
    this.enabled.set(true);
    if(!isPair(link)){this.participating.set(true);return}
    this.ownConsent=crypto.randomUUID();this.remoteConsent='';this.acked='';
    this.participating.set(false);this.note.set('Warte auf ausdrückliche Freigabe der anderen Person.');
    void this.control('hello','');
    this.helloTimer=window.setInterval(()=>{
      if(this.link!==link||!this.valid(link)){this.close();return}
      if(this.enabled()&&!this.participating())void this.control('hello','');
    },2500);
  }
  private async wire(type:string,id:string,text='',execution?:Execution,recipient=this.remoteConsent){
    const link=this.link;
    if(!link||!this.enabled()||!this.valid(link)||link.data.bufferedAmount>32768)return false;
    const t=isPair(link)?link.membership:link.ticket;
    const message:Wire={v:isPair(link)?'cc-pair-agent-1':'cc-agent-1',room:link.room,epoch:t.routeEpoch,
      from:t.localPeerId,to:t.remotePeerId,type,id,text};
    if(isPair(link)){
      if(!uuid(this.ownConsent)||(!['hello','ack','leave'].includes(type)&&(!this.participating()||!uuid(recipient))))return false;
      Object.assign(message,{membershipEpoch:link.membership.membershipEpoch,senderConsent:this.ownConsent,recipientConsent:recipient});
      if(execution)message.execution=execution;
    }
    const bytes=codec.encode(JSON.stringify(message));
    if(bytes.length>maxBytes)return false;
    try{
      const sent=await link.data.sendOpaque(bytes);
      return sent!==false&&this.link===link&&this.valid(link)
    }catch{return false}
  }
  private control(type:'hello'|'ack'|'leave',recipient:string){return this.wire(type,this.ownConsent,'',undefined,recipient)}
  private read(link:RoomLink,bytes:Uint8Array){
    if(!this.enabled()||!this.valid(link)||bytes.byteLength>maxBytes)return;
    let m:Wire;
    try{m=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes))}catch{return}
    const t=isPair(link)?link.membership:link.ticket;
    if(!m||m.v!==(isPair(link)?'cc-pair-agent-1':'cc-agent-1')||m.room!==link.room||m.epoch!==t.routeEpoch||
       m.from!==t.remotePeerId||m.to!==t.localPeerId||!uuid(m.id)||typeof m.text!=='string'||m.text.length>700)return;
    if(isPair(link)){
      const keys=['v','room','epoch','from','to','type','id','text','membershipEpoch','senderConsent','recipientConsent'];
      if(m.type==='answer')keys.push('execution');
      if(Object.keys(m).some(k=>!keys.includes(k))||m.membershipEpoch!==link.membership.membershipEpoch||
        !uuid(m.senderConsent)||typeof m.recipientConsent!=='string')return;
      const sender=m.senderConsent;
      if(this.oldConsent.has(sender))return;
      if(m.type==='hello'||m.type==='ack'||m.type==='leave'){
        if(m.text!==''||m.id!==sender||m.execution!==undefined)return;
        if(m.type==='leave'){
          if(sender!==this.remoteConsent||m.recipientConsent!==this.ownConsent)return;
          this.invalidateRemote();
          this.note.set('Andere Person hat die Freigabe beendet. Erneut gemeinsam erlauben.');
          return
        }
        if(m.type==='hello'&&m.recipientConsent!=='')return;
        if(m.type==='ack'&&m.recipientConsent!==this.ownConsent)return;
        if(this.remoteConsent&&this.remoteConsent!==sender)this.invalidateRemote();
        if(this.oldConsent.size>=100){this.close();return}
        this.remoteConsent=sender;
        if(this.acked!==sender||m.type==='hello'){
          this.acked=sender;void this.control('ack',sender)
        }
        if(m.type==='ack'){this.participating.set(true);this.note.set('Beide Freigaben aktiv. Nur ausdrücklich eingegebene öffentliche Aufgaben.')}
        return
      }
      if(!this.participating()||sender!==this.remoteConsent||m.recipientConsent!==this.ownConsent)return;
      if(m.type==='answer'&&!checkedExecution(m.execution))return;
      if(m.type!=='answer'&&m.execution!==undefined)return;
    }
    if(m.type==='cancel'){
      if(this.seen.size<100)this.seen.add(m.id);
      if(m.id===this.offer()?.id||m.id===this.waiting())this.stop(false);
      return
    }
    if(m.type==='answer'&&m.id===this.waiting()&&m.text.trim()){
      this.response.set(m.text);this.execution.set(checkedExecution(m.execution));this.waiting.set('');clearTimeout(this.timer);
      this.note.set('Antwort vom anderen Gerät · ungeprüft');return
    }
    if(m.type!=='ask'||!m.text.trim()||this.offer()||this.waiting()||this.seen.has(m.id)||
       this.seen.size>=100||Date.now()-this.last<1000)return;
    this.last=Date.now();this.seen.add(m.id);
    this.offer.set({id:m.id,text:m.text});this.note.set('Anfrage prüfen');
    this.timer=window.setTimeout(()=>this.stop(),180000);
  }
  private invalidateRemote(){
    if(this.remoteConsent)this.oldConsent.add(this.remoteConsent);
    this.remoteConsent='';this.acked='';this.participating.set(false);
    this.stop(false);this.response.set('');this.execution.set(undefined);
  }
  async ask(text:string){
    if(this.waiting()||this.offer()||this.sending()||!this.participating()||!text.trim()||text.length>700)return;
    const id=crypto.randomUUID(),link=this.link;
    this.response.set('');this.execution.set(undefined);this.waiting.set(id);this.sending.set(true);
    this.note.set('Warte auf Freigabe und Antwort');
    this.timer=window.setTimeout(()=>this.stop(),180000);
    const ok=await this.wire('ask',id,text);
    if(this.link!==link)return;
    this.sending.set(false);
    if(!ok&&this.waiting()===id){this.stop(false);this.note.set('Übertragung fehlgeschlagen. Verbindung prüfen.')}
  }
  review(){
    if(!this.response()||!this.enabled()||!this.participating()||this.offer()||this.waiting())return;
    this.offer.set({id:'local',text:'Prüfe diese fremde Aussage kritisch. Nenne fehlende Voraussetzungen: '+this.response().slice(0,600)});
    this.timer=window.setTimeout(()=>this.stop(),180000);
    void this.compute();
  }
  async compute(){
    const job=this.offer(),link=this.link;
    if(!job||!link||!this.valid(link)||this.controller||!this.enabled()||!this.participating())return;
    const ctl=this.controller=new AbortController();
    this.note.set('Lokales Modell arbeitet …');
    try{
      const answer=await this.infer(job.text,ctl.signal);
      if(!ctl.signal.aborted&&this.link===link&&this.valid(link)&&this.offer()===job&&this.participating()){
        const text=typeof answer==='string'?answer:answer.text;
        const execution=typeof answer==='string'?undefined:checkedExecution(answer.execution);
        if(isPair(link)&&!execution){this.note.set('Lokale Modell-Ausführung nicht bestätigt.');return}
        this.draft.set(text.trim().slice(0,700));this.draftExecution.set(execution);this.note.set('Entwurf vor dem Senden prüfen');
      }
    }catch{if(!ctl.signal.aborted)this.note.set('Browser-Qwen oder Adapter prüfen.')}
    finally{if(this.controller===ctl)this.controller=undefined}
  }
  async reply(){
    const job=this.offer(),link=this.link;
    if(!job||!link||!this.draft()||this.sending()||!this.participating())return;
    if(job.id==='local'){
      const feedback=this.draft();
      this.stop(false);void this.ask(feedback);return;
    }
    this.sending.set(true);
    const ok=await this.wire('answer',job.id,this.draft(),this.draftExecution());
    if(this.link!==link||this.offer()!==job)return;
    this.sending.set(false);
    if(ok)this.stop(false);else this.note.set('Antwort nicht übertragen. Verbindung prüfen.')
  }
  stop(notify=true){
    const id=this.waiting()||this.offer()?.id;
    if(id&&id!=='local'&&notify)void this.wire('cancel',id);
    clearTimeout(this.timer);this.controller?.abort();this.controller=undefined;
    this.offer.set(null);this.waiting.set('');this.draft.set('');this.draftExecution.set(undefined);this.note.set('');this.sending.set(false)
  }
  disable(){
    this.stop();
    if(this.pairMode()&&this.ownConsent&&this.remoteConsent)void this.control('leave',this.remoteConsent);
    this.enabled.set(false);this.participating.set(false);this.response.set('');this.execution.set(undefined);
    clearInterval(this.helloTimer);this.ownConsent='';this.remoteConsent='';this.acked='';this.oldConsent.clear()
  }
  close(){
    this.disable();this.detach?.();this.detach=undefined;this.link=undefined;
    clearTimeout(this.expiry);this.seen.clear();this.last=0;this.peer.set('');this.pairMode.set(false)
  }
}
