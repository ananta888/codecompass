import {ProxyToWorker} from 'dory-worker';
import {LIBLLAMA_VERSION} from 'dory-generated';
import {nativeSize, runProbe, sha256, version} from './probe.mjs';

const run = document.querySelector('#run');
const stop = document.querySelector('#stop');
const bar = document.querySelector('progress');
const status = document.querySelector('[role=status]');
const log = document.querySelector('pre');
let active;

async function local(path, size, signal) {
  const response = await fetch(new URL(path, import.meta.url), {
    mode: 'same-origin', redirect: 'error', credentials: 'omit', cache: 'no-store', signal,
  });
  if (!response.ok || Number(response.headers.get('content-length')) !== size)
    throw new Error('Missing or unexpected local asset ' + path);
  const bytes = new Uint8Array(await response.arrayBuffer());
  if (bytes.length !== size) throw new Error('Wrong local asset size');
  return bytes;
}

stop.onclick = () => active?.abort();
window.addEventListener('pagehide', () => active?.abort());
run.onclick = async () => {
  if (active) return;
  active = new AbortController();
  const {signal} = active;
  const timer = setTimeout(() => active.abort(new Error('Timed out')), 60000);
  run.disabled = true;
  stop.disabled = false;
  log.textContent = '';
  bar.value = 0;
  status.textContent = 'Checking local WASM and native capture…';
  try {
    if (!isSecureContext || !crossOriginIsolated || typeof SharedArrayBuffer !== 'function')
      throw new Error('Requires secure context and cross-origin isolation');
    if (LIBLLAMA_VERSION !== version) throw new Error('Worker version mismatch');
    const wasm = await local('./wllama.wasm', WASM_SIZE, signal);
    if (await sha256(wasm) !== WASM_SHA256) throw new Error('WASM digest mismatch');
    signal.throwIfAborted();
    const module = await WebAssembly.compile(wasm);
    const baseline = await local('./native.bin', nativeSize, signal);
    signal.throwIfAborted();
    const proxy = new ProxyToWorker({module, wasmPath: './wllama.wasm', compat: false}, 1, true, console);
    status.textContent = 'Running WASM CPU…';
    const result = await runProbe(proxy, baseline, signal, (count, event) => {
      bar.value = count;
      log.textContent += event + '\n';
    });
    signal.throwIfAborted();
    log.textContent = JSON.stringify({...result, wasmHash: WASM_SHA256}, null, 2);
    status.textContent = 'Passed 16/16 against native CPU and scalar reference. Worker unloaded.';
  } catch (error) {
    status.textContent = signal.aborted ? 'Stopped. ' + signal.reason.message : 'Failed. ' + String(error);
  } finally {
    clearTimeout(timer);
    active = undefined;
    run.disabled = false;
    stop.disabled = true;
  }
};
