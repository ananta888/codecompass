const url='http://127.0.0.1:18756';
export class Dory {
 private keys=new Map<string,number>();
 constructor(private token:string){}
 private async call(path:string,body?:object,abort?:AbortSignal){
  const res=await fetch(url+path,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+this.token,'Content-Type':'application/json'},
   body:body?JSON.stringify(body):undefined,redirect:'error',credentials:'omit',signal:abort??AbortSignal.timeout(10000)});
  if(!res.ok)throw Error('Lokaler Dory-Server · '+res.status);
  return res.json()
 }
 async check(){
  const m=await this.call('/v1/models'),slots=await this.call('/slots'),list=await this.call('/lora-adapters');
  if(!m.models?.some((x:any)=>x.name==='codecompass-dory')||![0,1,2,3,4].every(id=>slots.some((s:any)=>s.id===id&&s.n_ctx>=1024)))throw Error('Dory-Profil oder Rollenplätze fehlen.');
  this.keys.clear();
  for(const a of list)this.keys.set(a.path.split(/[\\/]/).pop(),a.id);
  if(this.keys.size<85)throw Error('Dory-Katalog fehlt.');
  return [...this.keys.keys()];
 }
 async answer(prompt:string,slot:number,key:string,temp:number,topP:number,limit:number,signal:AbortSignal){
  const names=await this.check();
  if(key&&!names.includes(key))throw Error('Dory-Adapter fehlt.');
  const id=this.keys.get(key);
  const result=await this.call('/completion',{prompt,id_slot:slot,cache_prompt:false,temperature:temp,top_p:topP,
    n_predict:limit,lora:id===undefined?[]:[{id,scale:1}],stream:false,stop:['<|im_end|>']},signal);
  if(result.id_slot!==slot||typeof result.content!=='string')throw Error('Falscher Rollenplatz');
  return result.content;
 }
}
