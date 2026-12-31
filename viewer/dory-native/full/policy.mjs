import {sha256} from '@noble/hashes/sha2.js';

export const tiny = Object.freeze({bytes: 470848, sha: '739ded305da23de74aec08f3469045df1603bbbd52691fc28092058dee9b074c'});
export const dmix = Object.freeze({bytes: 2687700128, sha: '432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d'});
export const cacheName = 'sha256-' + dmix.sha;
export const owner = 'codecompass:dory:owner';
export const resident = 'codecompass:dory:resident';
export const chunk = 4 * 1024 * 1024;
export const hex = data => Array.from(data, b => b.toString(16).padStart(2, '0')).join('');

export async function exclusive(locks, name, task) {
  if (!locks?.request) throw new Error('Web Locks unavailable');
  return locks.request(name, {mode: 'exclusive', ifAvailable: true}, lock => {
    if (!lock) throw new Error('Dory already running in another tab. Unload there, then take over here.');
    return task();
  });
}

export async function verify(file, identity, progress, sink) {
  try {
    if (file?.size !== identity.bytes) throw new Error('Wrong file length');
    const hash = sha256.create();
    for (let offset = 0; offset < file.size; offset += chunk) {
      const end = Math.min(file.size, offset + chunk);
      const bytes = new Uint8Array(await file.slice(offset, end).arrayBuffer());
      if (bytes.length !== end - offset) throw new Error('Short read');
      hash.update(bytes);
      if (sink) await sink.write(bytes);
      progress(end, file.size);
    }
    if (hex(hash.digest()) !== identity.sha) throw new Error('Wrong SHA-256');
    if (sink) await sink.close();
    return file;
  } catch (error) {
    if (sink) await sink.abort().catch(() => {});
    throw error;
  }
}

// An OPFS writable publishes only on close. A crashed writer can leave an empty
// placeholder, so the file name is never evidence of a successful import.
export async function weights({mode, file}, storage, progress) {
  if (mode === 'file') return verify(file, dmix, progress);
  if (!['import','cache','delete'].includes(mode)) throw new Error('Unknown source');
  const dir = await (await storage.getDirectory()).getDirectoryHandle('codecompass-dory', {create: true});
  if (mode === 'delete') {
    await dir.removeEntry(cacheName);
    return;
  }
  if (mode === 'import') {
    if (file?.size !== dmix.bytes) throw new Error('Wrong file length');
    const {quota, usage} = await storage.estimate();
    if (!Number.isFinite(quota - usage) || quota - usage < dmix.bytes + chunk)
      throw new Error('Insufficient quota. Choose file only.');
  }
  const handle = await dir.getFileHandle(cacheName, {create: mode === 'import'});
  if (mode === 'import') await verify(file, dmix, progress, await handle.createWritable());
  return verify(await handle.getFile(), dmix, progress);
}

export function evidence(words, phase, loops, requested) {
  if (!words.length || words.length % 3 || !['prefill','decode'].includes(phase))
    throw new Error('Bad operator trace');
  const events = [], seen = new Set();
  for (let i = 0; i < words.length; i += 3) {
    const [code, layer, loop] = words.subarray(i, i + 3);
    if (code === 0) {
      if (loop > loops || layer >= 512) throw new Error('Invalid virtual layer');
      if (loop) seen.add(loop);
      events.push({op:'GATED_DELTA_NET', backend:'wasm-cpu', layer, loop, phase, executions:1,
        webgpuRejected: requested});
    } else {
      const op = [null, 'MUL_MAT', 'SSM_CONV', 'FLASH_ATTN_EXT'][code];
      if (!requested || !op) throw new Error('Unexpected backend');
      events.push({op, backend:'webgpu', phase, executions:1});
    }
  }
  if (seen.size !== loops) throw new Error('Missing recurrent pass');
  return events;
}

export function requireMixed(events) {
  for (const phase of ['prefill','decode']) {
    if (!events.some(e => e.phase === phase && e.backend === 'webgpu') ||
        !events.some(e => e.phase === phase && e.op === 'GATED_DELTA_NET' &&
          e.backend === 'wasm-cpu' && e.webgpuRejected && e.loop > 0))
      throw new Error('Missing mixed execution during ' + phase + '. Select CPU explicitly.');
  }
}

// Keep logits for every synthetic step so a wrong reset cannot hide behind an unchanged argmax.
export async function exercise(step, reset) {
  const clean = new Map();
  for (const id of [0,1,2]) {
    for (const first of [true,false]) clean.set(id + ':' + first, await step(id, first));
    await reset(id);
  }
  for (const [id, first] of [[0,true],[1,true],[2,true],[0,false],[0,true],[1,false],[2,false],[0,false]]) {
    if (first) await reset(id);
    const expected = clean.get(id + ':' + first);
    const actual = await step(id, first);
    if (actual.token !== expected.token || actual.logits.length !== 260 ||
        actual.logits.some((x,i) => !Number.isFinite(x) || !Number.isFinite(expected.logits[i]) ||
          Math.abs(x - expected.logits[i]) > 1e-5 + 1e-4 * Math.abs(expected.logits[i])))
      throw new Error('Slot or reset divergence');
  }
  for (const id of [0,1,2]) await reset(id);
  return [...clean.values()];
}
