// Fixed free endpoint. Voice IDs are public Fish library references, not credentials.
export const fishVoices=[
 ['Deutsche Erzählstimme','a569d5af70c04cc1a8228ed3116de8a9'],
 ['Natasha Deutsch','88b185f908c04ebea8b6ff642c8fea82'],
 ['Frau Deutsch','baec97cc8d8044099a24bddb3ddacbd3']
] as const;
export type Turn={actor:number,text:string};

export class Fish {
 #key='';
 #until=0;
 #reason='';
 readonly sharedAvailable=location.protocol==='https:'&&document.querySelector('meta[name="cc-speech"]')?.getAttribute('content')==='session';
 shared=false;
 community(){
  this.clear();
  this.shared=this.sharedAvailable;
  return this.shared
 }
 connect(input:HTMLInputElement){
  this.clear();
  const key=input.value.trim();input.value='';
  if(!/^sk-or-[^\s]{8,}$/.test(key))return false;
  this.#key=key;return true
 }
 clear(){this.shared=false;this.#key='';this.#until=0;this.#reason=''}
 async synth(turn:Turn,speed:number,signal:AbortSignal){
  if(this.#until>Date.now())throw Error(this.#reason);
  if(!this.shared&&!this.#key)throw Error('Kein Sprachzugang');
  const headers:Record<string,string>={'Content-Type':'application/json'};
  if(!this.shared)headers['Authorization']='Bearer '+this.#key;
  const response=await fetch(this.shared?'/codecompass/api/audio/speech':'https://openrouter.ai/api/v1/audio/speech',{
   method:'POST',credentials:this.shared?'same-origin':'omit',cache:'no-store',redirect:'error',referrerPolicy:this.shared?'same-origin':'no-referrer',signal,
   headers,
   body:JSON.stringify({model:'fish-audio/s3-pro:free',voice:fishVoices[turn.actor][1],
    input:turn.text,response_format:'mp3',speed})
  });
  signal.throwIfAborted();
  if(!response.ok){
   const code=response.status;
   this.#reason=code===429?'Gratislimit erreicht':code===401||code===403?this.shared?'Bitte anmelden oder Zugriff prüfen':'OpenRouter-Schlüssel prüfen':'Fish Audio nicht verfügbar ('+code+')';
   if([401,402,403,429].includes(code)||code>=500){
    const retry=Number(response.headers.get('Retry-After'));
    this.#until=Date.now()+1000*Math.min(3600,Math.max(60,retry||0))
   }
   throw Error(this.#reason)
  }
  if(!/^(audio\/|application\/octet-stream)/i.test(response.headers.get('Content-Type')||''))throw Error('Keine Audiodaten');
  const bytes=await response.arrayBuffer();
  if(!bytes.byteLength||bytes.byteLength>16000000)throw Error('Ungültige Audiodaten');
  return bytes
 }
}
