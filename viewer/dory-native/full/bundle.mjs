import {build} from 'esbuild';
import {copyFileSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';

const variant = process.argv[2];
if (!['cpu','webgpu','check'].includes(variant)) throw new Error('Specify cpu, webgpu or check');
const dir = resolve(import.meta.dirname, '../../../build/dory-stage/full-cpu');
const out = resolve(dir, 'out-' + variant);
const site = resolve(dir, 'site-' + variant);
const check = variant === 'check';
const wasm = check ? Buffer.alloc(0) : readFileSync(resolve(out,'dory.wasm'));
if (!check && (!wasm.length || wasm.length > 64 * 1024 * 1024)) throw new Error('Unexpected artifact size');
const pin = {bytes:wasm.length, sha:createHash('sha256').update(wasm).digest('hex')};
for (const gpu of check ? [false,true] : [variant === 'webgpu']) {
  const result = await build({absWorkingDir:import.meta.dirname, entryPoints:['worker.mjs','page.mjs'],
    outdir:site, format:'esm', bundle:true, write:false, platform:'browser', external:['./dory.mjs'],
    define:{WASM_PIN:JSON.stringify(pin), DORY_GPU:String(gpu)}});
  if (result.outputFiles.some(f => /jsdelivr|huggingface\.co|OpenRouter|127\.0\.0\.1/.test(f.text)))
    throw new Error('Unexpected URL or provider in bundle');
  if (check) continue;
  mkdirSync(site);
  for (const f of result.outputFiles) writeFileSync(f.path, f.contents);
  for (const f of ['dory.mjs','dory.wasm']) copyFileSync(resolve(out,f), resolve(site,f));
  copyFileSync(resolve(dir,'tiny.gguf'), resolve(site,'tiny.gguf'));
  copyFileSync(resolve(import.meta.dirname,'index.html'), resolve(site,'index.html'));
  console.log(site, pin);
}
