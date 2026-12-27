import {Wllama} from '@wllama/wllama';
import {sha256} from '@noble/hashes/sha2.js';
import {bytesToHex} from '@noble/hashes/utils.js';

const base='b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897';
export async function hash(file:Blob){
 const h=sha256.create();
 for(let i=0;i<file.size;i+=8388608)h.update(new Uint8Array(await file.slice(i,i+8388608).arrayBuffer()));
 return bytesToHex(h.digest());
}
// Only the exact training GGUF has these offsets. Split tied weights by
// appending a view of the embedding bytes, without modifying the input file.
export async function untie(file:File){
 if(file.size!==1107409472||await hash(file)!==base)throw Error('Falsches Qwen-GGUF. Benötigt wird SHA-256 '+base);
 const end=5952036, data=5952064, offset=5960256, length=255252480;
 const bytes=new Uint8Array(await file.slice(0,data+32).arrayBuffer());
 bytes.fill(0,end);
 const v=new DataView(bytes.buffer);
 const u64=(at:number,n:number)=>v.setBigUint64(at,BigInt(n),true);
 u64(8,Number(v.getBigUint64(8,true))+1);
 u64(end,13);bytes.set(new TextEncoder().encode('output.weight'),end+8);
 v.setUint32(end+21,2,true);u64(end+25,2048);u64(end+33,151936);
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
