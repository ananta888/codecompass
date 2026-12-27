import {load,untie,miniModel} from '../app/runner';
import {defaults} from '../app/remote';
const field=(s:string)=>document.getElementById(s) as HTMLInputElement;
const result=field('result');
const questions=JSON.parse(field('data').textContent!);
const seconds=(start:number)=>Number(((performance.now()-start)/1000).toFixed(2));
field('go').onclick=async()=>{
 field('go').disabled=true;result.textContent='';result.dataset.done='';
 const started=performance.now();
 let engine:Awaited<ReturnType<typeof load>>|undefined;
 const provider=field('provider').value;
 const model=field('model').files?.[0],adapter=field('adapter').files?.[0];
 try{
  let setup=0;
  if(provider==='Qwen'){
   if(!model)throw Error('Modell fehlt');
   const mini=model.size===396705472;
   if(adapter&&!new RegExp('^wiki-'+(mini?'mini-':'')+'(luna|ananta|infinity)\\.gguf$').test(adapter.name))throw Error('LoRA passt nicht');
   engine=await load(mini?await miniModel(model,!!adapter):await untie(model),adapter);
   setup=seconds(started);
  }
  for(const {id,role,system,user} of questions){
   if(engine&&adapter&&!adapter.name.endsWith('-'+role.toLowerCase()+'.gguf'))continue;
   const start=performance.now();
   let answer='',output=0,actual='';
   if(engine){
    const prompt='<|im_start|>system\n'+system+'<|im_end|>\n<|im_start|>user\n'+user+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n';
    const stream=await engine.createCompletion({prompt,temperature:0,seed:42,max_tokens:64,stream:true,stop:['<|im_end|>']});
    for await(const part of stream){const s=part.choices[0]?.text??'';answer+=s;if(s)output++}
    actual=model!.size===396705472?'Qwen3-0.6B':'Qwen3-1.7B'
   }else{
    if(location.protocol!=='https:'||location.hostname!=='webrtc.ananta.de'||!['DeepSeek','OpenRouter'].includes(provider))throw Error('Auf dem angemeldeten WebRTC-Host öffnen');
    const req=await fetch('/codecompass/api/chat/completions',{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/json'},body:JSON.stringify({provider,model:defaults[provider as keyof typeof defaults],messages:[{role:'system',content:system},{role:'user',content:user}],stream:false,max_tokens:64,...provider==='DeepSeek'?{thinking:{type:'disabled'}}:{}}),signal:AbortSignal.timeout(90000)});
    if(!req.ok)throw Error('Gateway HTTP '+req.status);
    const data=await req.json();
    answer=data.choices[0].message.content;actual=data.model||defaults[provider as keyof typeof defaults];
    if(!answer)throw Error('Keine Antwort');
   }
   result.textContent+=JSON.stringify({id,role,provider,model:actual,adapter:engine?adapter?.name||'base':null,setup,seconds:seconds(start),chunks:output,answer})+'\n';
  }
 }catch(e){result.textContent+=JSON.stringify({error:String(e)})+'\n'}
 finally{result.dataset.done='yes';field('go').disabled=false;if(engine)await engine.exit()}
}
