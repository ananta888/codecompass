// Bundle only the operator page. --check exercises the same imports without a WASM artifact.
import {build} from 'esbuild';
import {execFileSync} from 'node:child_process';
import {copyFileSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {nativeHash, sha256} from './probe.mjs';

const here = import.meta.dirname;
const stage = resolve(here, '../../../build/dory-stage');
const port = resolve(stage, 'wasm-cpu/port');
const site = resolve(stage, 'wasm-cpu/site');
const check = process.argv[2] === '--check';
const baseline = resolve(stage, 'native/gdn-' + nativeHash + '.bin');
if (await sha256(readFileSync(baseline)) !== nativeHash) throw new Error('Bad native capture');
const wasm = resolve(port, 'src/wasm/wllama.wasm');
if (!check) {
  execFileSync(process.execPath, ['scripts/pack_wasm.js', 'out/wllama.wasm', wasm], {cwd: port});
  execFileSync(process.execPath, ['scripts/check_wasm_version.js'], {cwd: port, stdio: 'inherit'});
}
const bytes = check ? new Uint8Array() : readFileSync(wasm);
if (!check && (!bytes.length || bytes.length > 32 * 1024 * 1024)) throw new Error('Bad WASM size');
const result = await build({
  entryPoints: [resolve(here, 'page.mjs')], bundle: true, write: false, format: 'esm', platform: 'browser',
  alias: {'dory-worker': resolve(port, 'src/worker.ts'), 'dory-generated': resolve(port, 'src/workers-code/generated.ts')},
  define: {WASM_SIZE: String(bytes.length), WASM_SHA256: JSON.stringify(await sha256(bytes))},
});
const code = result.outputFiles[0].text;
if (/jsdelivr|huggingface\.co|WasmCompatFromCDN|generate_wasm_from_cdn/.test(code) ||
    !code.includes('dgdn_req') || !code.includes('dgdn_res') || !code.includes('b0-c7a2009'))
  throw new Error('Unexpected browser bundle');
if (check) {
  console.log('Source bundle checked in memory. No WASM or page emitted.');
} else {
  mkdirSync(site);
  copyFileSync(resolve(here, 'index.html'), resolve(site, 'index.html'));
  writeFileSync(resolve(site, 'probe.js'), code);
  copyFileSync(wasm, resolve(site, 'wllama.wasm'));
  copyFileSync(baseline, resolve(site, 'native.bin'));
  console.log(site);
}
