import {test} from 'node:test';
import {runInNewContext} from 'node:vm';
import {build} from 'esbuild';
import {nativeTiny} from './compare-tiny.mjs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {tiny as fixture} from './tiny.mjs';
import {cacheName, chunk, dmix, evidence, requireMixed, exclusive, exercise, owner, tiny, verify, weights} from './policy.mjs';
import {browserPlacement} from '../../compare-dory.mjs';

const stage = resolve(import.meta.dirname, '../../../build/dory-stage/full-cpu');
const digest = data => createHash('sha256').update(data).digest('hex');

test('staged synthetic bytes, archive edits and upstream backend exclusion remain pinned', () => {
  assert.equal(fixture.length, tiny.bytes);
  assert.equal(digest(fixture), tiny.sha);
  assert.equal(digest(readFileSync(resolve(stage,'tiny.gguf'))), tiny.sha);
  const backend = readFileSync(resolve(stage,'llama.cpp/ggml/src/ggml-backend.cpp'),'utf8');
  assert.match(backend, /strcmp\(name, "CPU"\).*strcmp\(name, "CUDA"\).*strcmp\(name, "MTL"\)/);
  assert.match(backend, /return 512u << 20/);
  assert.match(readFileSync(resolve(stage,'llama.cpp/src/models/dory2.cpp'),'utf8'), /dory-gdn-%d/);
});

test('stream verification caps reads and publishes only exact content', async () => {
  let commits = 0, aborted = 0, sizes = [];
  const sink = {async write(data) { sizes.push(data.length); }, async close() { commits++; }, async abort() { aborted++; }};
  const bytes = Buffer.alloc(chunk + 9, 18);
  const id = {bytes:bytes.length,sha:digest(bytes)};
  await verify(new Blob([bytes]), id, () => {}, sink);
  assert.deepEqual(sizes,[chunk,9]);
  bytes[chunk] = 19;
  await assert.rejects(verify(new Blob([bytes]), id, () => {}, sink), /SHA/);
  await assert.rejects(verify(new Blob([fixture]), dmix, assert.fail, sink), /length/);
  await assert.rejects(verify({size:tiny.bytes,slice:() => new Blob()},tiny,assert.fail,sink), /Short/);
  assert.equal(commits,1);
  assert.equal(aborted,3);
  await assert.rejects(weights({mode:'https://example.invalid'},null,assert.fail), /source/);
  await assert.rejects(weights({mode:'file',file:new Blob([fixture])},null,assert.fail), /length/);
});

test('cache refuses quota denial and incomplete data even under the pinned name', async () => {
  let opened = 0, removed = 0;
  const dir = {
    async getFileHandle(name, {create}) {
      assert.equal(name, cacheName);
      assert.equal(create, false);
      opened++;
      return {getFile:async () => new Blob([])};
    },
    async removeEntry(name) { assert.equal(name, cacheName); removed++; },
  };
  const storage = {
    getDirectory:async () => ({getDirectoryHandle:async name => {
      assert.equal(name, 'codecompass-dory');
      return dir;
    }}),
    estimate:async () => ({quota:dmix.bytes + chunk, usage:1}),
  };
  await assert.rejects(weights({mode:'import',file:{size:dmix.bytes}},storage,assert.fail),/quota/);
  assert.equal(opened,0);
  await assert.rejects(weights({mode:'cache'},storage,assert.fail),/length/);
  assert.equal(opened,1);
  assert.equal(removed,0);
  await weights({mode:'delete'},storage,assert.fail);
  assert.equal(removed,1);
});

test('only a successful nonwaiting lock grants work, no queued takeover', async () => {
  let held = false, finish;
  const locks = {async request(name, options, task) {
    assert.equal(name,owner);
    assert.deepEqual(options,{mode:'exclusive',ifAvailable:true});
    if (held) return task(null);
    held = true;
    try { return await task({name}); } finally { held = false; }
  }};
  const first = exclusive(locks,owner,() => new Promise(resolve => finish = resolve));
  await assert.rejects(exclusive(locks,owner,assert.fail),/already running/);
  finish();
  await first;
  assert.equal(await exclusive(locks,owner,() => 'claimed'),'claimed');
  await assert.rejects(exclusive(null,owner,assert.fail),/unavailable/);
});

test('real trace format requires recurrence in every pass and distinguishes a GPU request', () => {
  const phase = p => evidence(Uint32Array.of(0,0,1,0,2,2),p,2,true);
  const events = [...phase('prefill'), ...phase('decode')];
  assert.equal(browserPlacement(events,2),'wasm-cpu');
  assert.throws(() => requireMixed(events), /prefill/);
  const witness = phase => evidence(Uint32Array.of(0,0,1,0,2,2,1,0,0),phase,2,true);
  for (const [only,missing] of [['prefill','decode'],['decode','prefill']]) {
    const partial = [...witness(only),...phase(missing)];
    assert.throws(() => requireMixed(partial), new RegExp(missing));
    assert.equal(browserPlacement(partial,2),'unverified');
  }
  const both = [...witness('prefill'),...witness('decode')];
  requireMixed(both);
  assert.equal(browserPlacement(both,2),'mixed');
  assert.equal(browserPlacement([...events, {op:'MUL_MAT',backend:'webgpu',executions:1}],2),'unverified');
  assert.throws(() => evidence(Uint32Array.of(0,0,1),'prefill',2,true),/Missing/);
  assert.throws(() => evidence(Uint32Array.of(1,0,0),'decode',1,false),/Unexpected/);
});

test('tiny schedule catches cross-role resets and logit drift with unchanged tokens', async () => {
  for (const defect of ['none','global','drift']) {
    const pos = [0,0,0];
    let calls = 0;
    async function step(id,first) {
      if (first) pos[id] = 0;
      const logits = Array(260).fill(++pos[id] + id);
      if (++calls === 14 && defect === 'drift') logits[257] += 1;
      return {token:1,logits};
    }
    const result = exercise(step,id => { if (defect === 'global') pos.fill(0); else pos[id] = 0; });
    if (defect !== 'none') await assert.rejects(result,/divergence/);
    else { assert.equal((await result).length,6); assert.deepEqual(pos,[0,0,0]); }
  }
});

test('native comparison checks all 260 logits including the reset repeat', () => {
  const rows = Array.from({length:8},(_,i) => ({
    slot:Math.floor(i/2)%3, step:i%2, token:7, prompt:[1,2,3,4,5], logits:Array(260).fill(0.125),
  }));
  const capture = {loops:2,version:'c7a2009-full-v1-cpu',samples:structuredClone(rows.slice(0,6))};
  nativeTiny(rows,capture,2);
  assert.throws(() => nativeTiny(rows,capture,3), /Incompatible/);
  rows[7].logits[259] = NaN;
  assert.throws(() => nativeTiny(rows,capture,2), /divergence/);
});

test('lab page blocks a second owner, aborts during load and ignores stale worker events', async () => {
  const bundle = await build({entryPoints:[resolve(import.meta.dirname,'page.mjs')],write:false,bundle:true,
    format:'esm', platform:'browser', define:{DORY_GPU:'false','import.meta.url':JSON.stringify('https://test.invalid/page.js')}});
  const elements = {}, workers = [];
  const get = name => elements[name] ??= {value:'2',files:[]};
  let busy = true;
  const locks = {request:async (name,options,task) => task(busy ? null : {name})};
  const page = {};
  runInNewContext(bundle.outputFiles[0].text, {
    document:{getElementById:get,querySelector:get}, navigator:{locks}, top:page,self:page,
    location:{origin:'https://test.invalid'},isSecureContext:true,crossOriginIsolated:true,
    URL,AbortSignal,TextEncoder,addEventListener(){},setTimeout,clearTimeout,
    Worker:class {
      constructor() { workers.push(this); }
      postMessage(msg) { this.msg = msg; }
      terminate() { this.stopped = true; }
    },
  });
  await get('tiny').onclick();
  assert.equal(workers.length,0);
  assert.match(get('[role=status]').textContent,/another tab/);
  busy = false;
  const first = get('tiny').onclick();
  assert.equal(workers[0].msg.mode,'tiny');
  get('stop').onclick();
  await first;
  assert.ok(workers[0].stopped);
  const next = get('tiny').onclick();
  workers[0].onmessage({data:{kind:'text',data:'stale'}});
  assert.equal(get('answer').textContent,'');
  workers[1].onmessage({data:{kind:'fixture',data:{}}});
  await next;
  assert.ok(workers[1].stopped);
  assert.equal(get('setup').disabled,false);
});
