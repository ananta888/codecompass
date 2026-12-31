import {exclusive, resident, tiny, weights, verify, chunk, hex, evidence, requireMixed, exercise, dmix} from './policy.mjs';
import {sha256} from '@noble/hashes/sha2.js';
import createRuntime from './dory.mjs';

const send = (kind, data) => postMessage({kind, data});
const progress = (done,total) => send('progress', {done,total});
const gpu = DORY_GPU;
let runtime, loops, ready = false, running = false, started = false;

async function local(path, expected) {
  const response = await fetch(new URL(path, import.meta.url), {
    mode:'same-origin', redirect:'error', credentials:'omit', cache:'no-store', referrerPolicy:'no-referrer',
  });
  if (!response.ok || +response.headers.get('content-length') !== expected.bytes) throw new Error('Asset size mismatch');
  return verify(await response.blob(), expected, () => {});
}

function check(code) {
  if (code < -1) throw new Error(runtime.UTF8ToString(runtime._dory_error() >>> 0));
  return code;
}
function words(ptr, n) {
  if (n < 1 || n > 8192) throw new Error('Invalid result length');
  return new Uint32Array(runtime.HEAPU8.buffer, ptr >>> 0, n).slice();
}

async function open(file, synthetic) {
  const {FS, WORKERFS} = runtime;
  FS.mount(WORKERFS, {blobs:[{name:'model.gguf', data:file}]}, '/weights');
  try {
    if (FS.stat('/weights/model.gguf').size !== file.size) throw new Error('Worker file size mismatch');
    for (const estimate of [1,0]) {
      send('phase', estimate ? 'Estimating allocations' : 'Loading weights');
      check(await runtime._dory_load(loops, +synthetic, estimate));
      const report = JSON.parse(runtime.UTF8ToString(runtime._dory_report() >>> 0));
      if (report.loops !== loops || report.slots !== 3 || report.attentionKV !== 'last_loop')
        throw new Error('Runtime configuration mismatch');
      send('memory', {...report, estimate:!!estimate, synthetic, heap:runtime.HEAPU8.byteLength});
    }
  } finally { FS.unmount('/weights'); }
}

async function step(id, first, synthetic) {
  const token = check(await runtime._dory_step(id, +first));
  const trace = evidence(words(runtime._dory_trace(), runtime._dory_count()), first ? 'prefill' : 'decode', loops, gpu);
  const prompt = Array.from(words(runtime._dory_prompt(), runtime._dory_tokens()));
  if (synthetic) {
    if (runtime._dory_vocab() !== 260) throw new Error('Unexpected fixture vocabulary');
    const logits = Array.from(new Float32Array(runtime.HEAPU8.buffer, runtime._dory_logits() >>> 0, 260));
    return {slot:id, step:first ? 0 : 1, prompt, token, logits, trace};
  }
  const ptr = runtime._dory_piece() >>> 0;
  return {token, prompt, trace, piece:runtime.HEAPU8.slice(ptr, ptr + runtime._dory_length())};
}
const reset = async id => check(await runtime._dory_reset(id));

async function generate(id) {
  if (!Number.isInteger(id) || id < 0 || id >= 3) throw new Error('Unknown slot');
  const decoder = new TextDecoder(), tokens = [], placement = [];
  let inputSha256, prompt;
  for (let i = 0; i < 32; ++i) {
    const result = await step(id, i === 0, false);
    if (!i) {
      prompt = result.prompt;
      inputSha256 = hex(sha256(new TextEncoder().encode(JSON.stringify([id, loops, 'last_loop', 42, 0, 32, prompt]))));
    }
    placement.push(...result.trace);
    if (result.token === -1) break;
    tokens.push(result.token);
    send('text', decoder.decode(result.piece, {stream:true}));
  }
  send('text', decoder.decode());
  await reset(id);
  if (gpu) requireMixed(placement);
  send('result', {backend:gpu ? 'mixed' : 'wasm-cpu', modelSha256:dmix.sha, inputSha256, prompt,
    tokens, loops, slot:id, attentionKV:'last_loop', seed:42, temperature:0,
    finishReason:tokens.length === 32 ? 'length' : 'stop', placement:placement.filter(e => e.loop !== 0),
    fixedLayerGdn:placement.filter(e => e.loop === 0)});
}

async function start(request) {
  loops = request.loops;
  if (![1,2,3,4].includes(loops)) throw new Error('Invalid loop budget');
  if (request.mode === 'delete') {
    await weights(request, navigator.storage, progress);
    send('deleted');
    return;
  }
  if (gpu && (!navigator.gpu || !WebAssembly.Suspending)) throw new Error('WebGPU or JSPI unavailable');
  send('phase','Verifying WASM and tiny fixture');
  const wasm = await local('./dory.wasm', WASM_PIN);
  runtime = await createRuntime({wasmBinary:await wasm.arrayBuffer(), print:() => {}, printErr:() => {},
    progress:value => progress(Math.round(value * 100), 100)});
  const version = runtime.UTF8ToString(runtime._dory_version() >>> 0);
  if (version !== 'c7a2009-full-v1-' + (gpu ? 'webgpu' : 'cpu')) throw new Error('Runtime version mismatch');
  runtime.FS.mkdir('/weights');
  // WORKERFS normally reads one entire requested span. Cap each synchronous Blob slice.
  const ops = runtime.WORKERFS.stream_ops;
  const read = ops.read;
  ops.read = function(stream, buffer, offset, length, position) {
    let n = 0;
    while (n < length) {
      const got = read.call(this, stream, buffer, (offset + n) >>> 0, Math.min(chunk,length - n), position + n);
      if (!got) break;
      n += got;
    }
    return n;
  };
  await open(await local('./tiny.gguf', tiny), true);
  const samples = await exercise((id, first) => step(id, first, true), reset);
  await runtime._dory_close();
  if (gpu) for (const id of [0,1,2])
    requireMixed(samples.filter(s => s.slot === id).flatMap(s => s.trace));
  send('fixture', {version, loops, samples});
  if (request.mode === 'tiny') return;
  send('phase', 'Verifying local DMix bytes');
  const file = await weights(request, navigator.storage, progress);
  await open(file, false);
  ready = true;
  send('ready');
}

function fail(error) { send('failed', String(error.message || error).slice(0, 240)); }
onmessage = async ({data}) => {
  try {
    if (data.kind === 'start' && !started) {
      started = true;
      await exclusive(navigator.locks, resident, async () => {
        await start(data);
        // Keep the resident lock even while idle. The owner terminates us on all exit paths.
        await new Promise(() => {});
      });
    } else if (data.kind === 'ask' && ready && !running) {
      running = true;
      await generate(data.id);
      running = false;
    } else throw new Error('Unexpected operation');
  } catch (error) { fail(error); }
};
