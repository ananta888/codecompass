import {Wllama} from '@wllama/wllama';
import {sha256} from '@noble/hashes/sha2.js';
import {bytesToHex} from '@noble/hashes/utils.js';

const base='b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897';
export async function hash(file:Blob){
 const h=sha256.create();
 for(let i=0;i<file.size;i+=8388608)h.update(new Uint8Array(await file.slice(i,i+8388608).arrayBuffer()));
 return bytesToHex(h.digest());
}
const miniBase='ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a';
export async function miniModel(file:File,adapter:boolean){
 if(file.size!==396705472||await hash(file)!==miniBase)throw Error('Falsches Mini-GGUF');
 return adapter?splitOutput(file,5952180,5952192,5956288,127626240,1024):file
}
// Only the exact training GGUF files have these offsets. Split tied weights by
// appending a view of the embedding bytes, without modifying the input file.
export async function untie(file:File){
 if(file.size!==1107409472||await hash(file)!==base)throw Error('Falsches Qwen-GGUF. Benötigt wird SHA-256 '+base);
 return splitOutput(file,5952036,5952064,5960256,255252480,2048)
}
async function splitOutput(file:File,end:number,data:number,offset:number,length:number,width:number){
 const bytes=new Uint8Array(await file.slice(0,Math.ceil((end+53)/32)*32).arrayBuffer());
 bytes.fill(0,end);
 const v=new DataView(bytes.buffer);
 const u64=(at:number,n:number)=>v.setBigUint64(at,BigInt(n),true);
 u64(8,Number(v.getBigUint64(8,true))+1);
 u64(end,13);bytes.set(new TextEncoder().encode('output.weight'),end+8);
 v.setUint32(end+21,2,true);u64(end+25,width);u64(end+33,151936);
 v.setUint32(end+41,14,true);u64(end+45,file.size-data);
 return new File([bytes,file.slice(data),file.slice(offset,offset+length)],'Qwen3.gguf');
}
export async function binary(id:string){
 const zipped=new Blob([Uint8Array.from(atob(document.getElementById(id)!.textContent!),c=>c.charCodeAt(0))]);
 return new Response(zipped.stream().pipeThrough(new DecompressionStream('gzip')),{headers:{'Content-Type':'application/wasm'}}).blob();
}
export async function load(model:File,adapter?:Blob){
 const url=URL.createObjectURL(await binary('wasm'));
 const engine=new Wllama({default:url});
 try{
  await engine.loadModel([model],{n_ctx:1024,n_batch:128,n_ubatch:128,n_threads:1,n_gpu_layers:0,warmup:false,
   lora_adapters:adapter?[{blob:adapter,scale:1}]:[]});
  return engine;
 }catch(e){await engine.exit().catch(()=>{});throw e}
 finally{URL.revokeObjectURL(url)}
}
