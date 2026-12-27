const root='/codecompass/api/auth';
let inFlight:Promise<any>|undefined,lastAttempt=0;
export function loginUrl(){return root+'/login?'+new URLSearchParams({return:location.hash}).toString()}
export async function readSession(){
 const r=await fetch(root+'/session',{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(8000)});
 if(!r.ok)throw Error('Sitzung nicht erreichbar');return r.json()
}
export async function sessionWithSSO(){
 const d=await readSession();
 if(d.authenticated||location.origin!=='https://webrtc.ananta.de')return d;
 if(inFlight)return inFlight;
 if(Date.now()-lastAttempt<30000)return d;
 lastAttempt=Date.now();
 inFlight=(async()=>{
  const frame=document.createElement('iframe');frame.hidden=true;frame.title='Ananta SSO Abgleich';
  frame.setAttribute('sandbox','allow-scripts allow-same-origin');frame.referrerPolicy='same-origin';
  frame.src=root+'/login?mode=silent';
  document.body.append(frame);
  try{
   for(const delay of [350,650,1100,1500,1700]){
    await new Promise(resolve=>setTimeout(resolve,delay));
    const s=await readSession();if(s.authenticated)return s
   }
   return d
  }finally{frame.remove()}
 })();
 try{return await inFlight}finally{inFlight=undefined}
}
