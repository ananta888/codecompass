import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {test} from 'node:test';
import {runInNewContext} from 'node:vm';
import {build} from 'esbuild';
import {gdnCases} from '../../dory-gdn-fixture.mjs';
import {encodeCase} from '../wire.mjs';
import {nativeHash, runProbe, version} from './probe.mjs';

const stage = resolve(import.meta.dirname, '../../../build/dory-stage');
const dir = resolve(stage, 'wasm-cpu');
const baseline = readFileSync(resolve(stage, 'native/gdn-' + nativeHash + '.bin'));
async function staged(source) {
  const bundle = await build({entryPoints: [resolve(dir, 'port/src', source)],
    write: false, bundle: true, format: 'esm'});
  return import('data:text/javascript;base64,' + Buffer.from(bundle.outputFiles[0].contents).toString('base64'));
}
const {glueSerialize} = await staged('glue/glue.ts');
const {ProxyToWorker} = await staged('worker.ts');
const {LLAMA_CPP_WORKER_CODE} = await staged('workers-code/generated.ts');
const start = {protocol: 'dgdn-v1', version, success: true};

function packet(frame) {
  const raw = glueSerialize({_name: 'dgdn_req', frame});
  const size = Buffer.alloc(4);
  size.writeUInt32LE(raw.length);
  return Buffer.concat([size, raw]);
}

function host(input) {
  const result = spawnSync(resolve(dir, 'host'), {input, timeout: 10000, killSignal: 'SIGKILL',
    maxBuffer: 16 * 1024 * 1024});
  if (result.error) throw result.error;
  return result;
}

test('host C++ action and real wllama GLUE reproduce ROOT’s complete native baseline', async () => {
  const requests = [...gdnCases()].map(({request}) => packet(encodeCase(request)));
  const result = host(Buffer.concat(requests));
  assert.equal(result.status, 0, result.stderr.toString().slice(0, 500));
  let offset = 0, index = 0, exits = 0;
  // Exercise the staged proxy and worker JS in Node. Stand in only for Worker transport,
  // Emscripten startup and the heap. Each reply comes from the actual host action above.
  const proxy = new ProxyToWorker({compat: false}, 1, true, console);
  const heap = new Uint8Array(2 * 1024 * 1024);
  const input = 4, output = 512 * 1024;
  const abi = {
    wllama_start: () => JSON.stringify(start),
    wllama_malloc: size => size === requests[index].length - 4 ? input : 0,
    wllama_action(name, address) {
      assert.equal(name, 'dory_gdn');
      assert.equal(address, input);
      const frame = requests[index++].subarray(4);
      assert.ok(frame.equals(heap.subarray(input, input + frame.length)));
      const size = result.stdout.readUInt32LE(offset);
      heap.set(result.stdout.subarray(offset, offset + 4), input);
      offset += 4;
      heap.set(result.stdout.subarray(offset, offset + size), output);
      offset += size;
      return output;
    },
  };
  const ctx = {
    RUN_OPTIONS: {nbThread: 1, pathConfig: {'wllama.wasm': 'local'}},
    Uint8Array, heap, abi,
    postMessage: (msg, transfer) => proxy.onRecvMsg({data: structuredClone(msg, {transfer})}),
  };
  runInNewContext(LLAMA_CPP_WORKER_CODE + `
    function wModuleInit() {
      Module.wasmMemory = heap;
      Module.cwrap = name => abi[name];
      Module.onRuntimeInitialized();
    }`, ctx);
  proxy.moduleInit = files => {
    assert.deepEqual(files, []);
    proxy.worker = {
      postMessage(msg, options) { ctx.onmessage({data: structuredClone(msg, options)}); },
      terminate() { exits++; },
    };
    return proxy.pushTask({verb: 'module.init', args: [], callbackId: proxy.taskId++});
  };
  const receipt = await runProbe(proxy, baseline, new AbortController().signal, count => assert.equal(count, index));
  assert.equal(index, 16);
  assert.equal(offset, result.stdout.length);
  assert.equal(receipt.outputHash, nativeHash);
  assert.equal(exits, 1);
});

test('host rejects unsafe GLUE lengths, type, wrong loop, reset or slot and invalidates the session', () => {
  const first = packet(encodeCase(gdnCases().next().value.request));
  for (const [pos, value] of [[4, 0], [8, 2], [12, 0], [20, 6], [24, 0xffffffff],
    [28, 1], [32, 2], [36, 2], [40, 1], [44, 0]]) {
    const bad = Buffer.from(first);
    bad.writeUInt32LE(value, pos);
    const result = host(bad);
    assert.equal(result.status, 6, 'invalid field at ' + pos);
    assert.equal(result.stdout.length, 0);
  }
  assert.equal(host(Buffer.alloc(4, 255)).status, 3);
  assert.equal(host(Buffer.concat([first, first])).status, 6);
});

test('wrong version, protocol, baseline and completion each unload without continuing', async () => {
  for (const change of ['version', 'protocol', 'baseline', 'event']) {
    let calls = 0, exits = 0;
    const proxy = {
      moduleInit() {},
      wllamaStart() { return {...start, [change]: 'wrong'}; },
      wllamaAction() { calls++; return {_name: 'dgdn_res', event: 'WebGPU completed', record: baseline.subarray(0, 885136)}; },
      async wllamaExit() { exits++; },
    };
    const source = change === 'baseline' ? new Uint8Array(baseline.length) : baseline;
    await assert.rejects(runProbe(proxy, source, new AbortController().signal, assert.fail),
      /version or protocol|native capture|CPU completion/);
    assert.equal(exits, 1);
    assert.equal(calls, change === 'event' ? 1 : 0);
  }
});

test('abort before init and during an outstanding action unload exactly once', async () => {
  for (const early of [false, true]) {
    const ctrl = new AbortController();
    let exits = 0, calls = 0, rejectTask;
    const proxy = {
      moduleInit() { assert.ok(!early); },
      wllamaStart() { return start; },
      wllamaAction() {
        calls++;
        return new Promise((_, reject) => {
          rejectTask = reject;
          queueMicrotask(() => ctrl.abort());
        });
      },
      async wllamaExit() { exits++; rejectTask?.(ctrl.signal.reason); },
    };
    if (early) ctrl.abort();
    await assert.rejects(runProbe(proxy, baseline, ctrl.signal, assert.fail), {name: 'AbortError'});
    assert.equal(exits, 1);
    assert.equal(calls, early ? 0 : 1);
  }
});
