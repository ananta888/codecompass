// Source staging only. No package manager, toolchain download, git checkout or network.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {copyFileSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';

const here = import.meta.dirname;
const stage = resolve(here, '../../../build/dory-stage');
const port = resolve(stage, 'wasm-cpu/port');
const pin = 'c7a2009584dce855eb7dece379010e89f1ceb521';
const wref = '334dd6b449006215d73f6597d35143a486aac088';
const digest = file => createHash('sha256').update(readFileSync(file)).digest('hex');
const llama = resolve(stage, 'llama.cpp.tar.gz');
const wllama = resolve(stage, 'wllama.tar.gz');
if (digest(llama) !== '29e2cb8129150a2fe2f25b2ca88434694994e7cf36000632b4cb757af8abbf87' ||
    digest(wllama) !== '7b4a7df86ef89c255aaeb7b7249d6e04fde34e04268a887f66a3e69ec0af4eb7')
  throw new Error('Dory source archive mismatch');

mkdirSync(resolve(stage, 'wasm-cpu'), {recursive: true});
mkdirSync(port); // Never overwrite another experiment or an existing build.
process.chdir(port);
function extract(archive, dest, prefix, names) {
  execFileSync('tar', ['-xzf', archive, '--no-same-owner', '--strip-components=1', '-C', dest,
    ...names.map(name => prefix + '/' + name)]);
}
mkdirSync('llama.cpp');
extract(llama, 'llama.cpp', 'llama.cpp-' + pin, ['ggml', 'LICENSE']);
extract(wllama, '.', 'wllama-' + wref, ['LICENCE', 'package.json', 'cpp/glue.hpp',
  'cpp/generate_glue_prototype.js', 'scripts/build_worker.sh', 'scripts/pack_wasm.js',
  'scripts/check_wasm_version.js', 'src/glue', 'src/worker.ts', 'src/utils.ts',
  'src/workers-code/llama-cpp.js', 'src/wasm/wllama.js']);
for (const [file, dst] of [['CMakeLists.txt', 'CMakeLists.txt'], ['action.cpp', 'cpp/action.cpp'],
  ['../gdn.hpp', 'cpp/gdn.hpp']]) copyFileSync(resolve(here, file), dst);
writeFileSync('cpp/glue.hpp', readFileSync(resolve(here, 'messages.hpp')), {flag: 'a'});

// Keep the pinned worker's actual initialization, queue, GLUE codec and WASM calls.
function edit(file, changes) {
  let src = readFileSync(file, 'utf8');
  for (const [pattern, replacement] of changes) {
    const next = src.replace(pattern, replacement);
    if (next === src) throw new Error('Missing patch anchor in ' + file + ': ' + pattern);
    src = next;
  }
  writeFileSync(file, src);
}
edit('cpp/glue.hpp', [
  [/\/\/ Message for actions[^]*?struct glue_msg_gdn_req/, 'struct glue_msg_gdn_req'],
  ['name(name), handler(handler), dtype(dtype)', 'name(name), dtype(dtype), handler(handler)'],
]);
edit('src/utils.ts', [
  [/^import [^]*?export const isString =/, 'export const isString ='],
  [/export const MMPROJ_FILE_NAME[^]*?export const isSafariMobile =/, 'export const isSafariMobile ='],
  [/\/\*\*\n \* Convert callback[^]*/, ''],
  ["  return new Worker(workerURL, { type: 'module' });",
    "  try { return new Worker(workerURL, { type: 'module' }); } finally { URL.revokeObjectURL(workerURL); }"],
]);
edit('scripts/build_worker.sh', [
  [/# change to the llama.cpp directory[^]*?# change to the root/, 'BUILD_NUMBER=0\nSHORT_HASH=c7a2009\n# change to the root'],
  [/process_file .\/src\/workers-code\/opfs-utils.js[^]*/, ''],
]);
edit('src/worker.ts', [
  [/  \/\/ rpc worker: serves[^]*?  private parseResult/, '  private parseResult'],
  [/    \/\/ handle fs.read_req[^]*?    \/\/ handle task result/, '    // handle task result'],
  ['  canUseAsyncFileRead,\n', ''],
  ['  isString,\n', ''],
  ['    this.useAsyncFile = canUseAsyncFileRead(resources.compat);', '    this.useAsyncFile = false;'],
  [/  WEBGPU_POLL_PATCH_CODE,\n  RPC_TRANSPORT_WORKER_CODE,\n/, ''],
  [/import \{ WllamaError[^]*?from '.\/storage\/opfs';/,
    'class WllamaError extends Error { constructor(msg: string, _kind: string) { super(msg) } }\n' +
    'class WllamaRuntimeError extends WllamaError {}'],
  [/  \/\/ if jsPath[^]*?  compat: boolean;/, '  module: WebAssembly.Module;\n  compat: boolean;'],
  [/  \/\/ the compiled module[^]*?  getEmbeddedModuleCode\(/, '  getEmbeddedModuleCode('],
  [/    let wasmModule: WebAssembly.Module;[^]*?    let mainModuleCode =/,
    `    if (ggufFiles.length || rpc || this.nbThread !== 1 || this.resources.compat)
      throw new Error('Only the model-free CPU fixture is enabled');
    this.throwIfExited();
    const wasmModule = this.resources.module;
    const moduleCode = JSPI_STUB + this.getEmbeddedModuleCode(wasmModule);
    let mainModuleCode =`],
  ['      WEBGPU_POLL_PATCH_CODE,\n', ''],
  ['      RPC_TRANSPORT_WORKER_CODE,\n', ''],
  [/        \/\/ pthread workers[^]*?        wasmModule,/, '        null, false, wasmModule,'],
  [/    \/\/ without async read[^]*?    return res;/, '    return res;'],
  ['async wllamaStart(): Promise<number>', 'async wllamaStart(): Promise<{success: boolean, version: string, protocol: string}>'],
  ['args: [name, encodedMsg],\n      callbackId: this.taskId++,\n    });',
    'args: [name, encodedMsg],\n      callbackId: this.taskId++,\n    }, [encodedMsg.buffer as ArrayBuffer]);'],
  ["    if (sections.length === 0)", "    if (sections.length !== 1)"],
  ["    this.worker.onmessage = this.onRecvMsg.bind(this);",
    "    this.worker.onmessage = this.onRecvMsg.bind(this);\n    this.worker.onmessageerror = () => this.abort('Bad worker message', '');"],
  ['      this.worker.terminate();', '      this.worker.terminate();\n      this.worker = undefined;'],
]);
edit('src/workers-code/llama-cpp.js', [
  ['      rpcFailAll();', ''],
  [/let wllamaDebug;\nlet wllamaRpcServe;\n/, ''],
  [/\/\/ MODEL FILES[^]*?const callWrapper =/, 'const callWrapper ='],
  ['    opfsCloseAll();', ''],
  [/  \/\/ fs.read_res arrives[^]*?  if \(!callbackId\)/, '  if (!callbackId)'],
  [/  if \(verb === 'fs.add'\) [^]*?  if \(verb === 'wllama.start'\)/, "  if (verb === 'wllama.start')"],
  [/  if \(verb === 'wllama.debug'\)[^]*/, '};\n'],
  [/      if \(argRpc\) \{[^]*?      Module.onRuntimeInitialized =/,
    "      if (argRpc || argUseAsyncFile) throw new Error('Unexpected worker configuration');\n      Module.onRuntimeInitialized ="],
  [/        wllamaDebug = callWrapper[^]*?        msg\(\{ callbackId, result: null \}\);/, '        msg({ callbackId, result: null });'],
  ["  const { verb, args, callbackId } = e.data;", `  const { verb, args, callbackId } = e.data;
  if (!['module.init', 'wllama.start', 'wllama.action', 'wllama.exit'].includes(verb)) {
    msg({ callbackId, err: 'Unsupported fixture operation' });
    return;
  }`],
  ["    // >>> 0: a wasm32 pointer", `    if (argAction !== 'dory_gdn' || !(argEncodedMsg instanceof Uint8Array) ||
        ![186668, 373292].includes(argEncodedMsg.length)) throw new Error('Bad fixture frame');
    // >>> 0: a wasm32 pointer`],
  ['    // copy data to wasm heap', "    if (!inputPtr) throw new Error('Invalid GDN request');"],
  ['    // copy the output buffer to JS heap', "    if (!outputLen || outputLen > 886000) throw new Error('Invalid GDN response');"],
]);
execFileSync(process.execPath, ['cpp/generate_glue_prototype.js']);
execFileSync('bash', ['scripts/build_worker.sh']);
if (!readFileSync('src/workers-code/generated.ts', 'utf8').includes("LIBLLAMA_VERSION = 'b0-c7a2009'"))
  throw new Error('Worker version mismatch');
console.log(port);
