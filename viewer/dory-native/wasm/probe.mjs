import {gdnCases} from '../../dory-gdn-fixture.mjs';
import {checkCase, completion, encodeCase} from '../wire.mjs';

export const nativeHash = '9d50737fbd273cb59134875678042f09dccbf9c1581f3014dc5c484d70032633';
export const nativeSize = 13768960;
export const version = 'b0-c7a2009';
const inputHash = '2131598d60cba761a2d57af5f615eea0336a833fa9f4224d2b6135b0c2a40c79';

export async function sha256(bytes) {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return Array.from(hash, b => b.toString(16).padStart(2, '0')).join('');
}

// The page supplies a fresh proxy per run. Worker termination also rejects all queued calls.
export async function runProbe(proxy, baseline, signal, progress) {
  let closing;
  const stop = () => closing ??= proxy.wllamaExit();
  signal.addEventListener('abort', stop, {once: true});
  try {
    signal.throwIfAborted();
    if (baseline.length !== nativeSize || await sha256(baseline) !== nativeHash)
      throw new Error('Unverified native capture');
    const cases = [...gdnCases()];
    const frames = cases.map(({request}) => encodeCase(request));
    const input = new Uint8Array(await new Blob(frames).arrayBuffer());
    if (cases.length !== 16 || await sha256(input) !== inputHash) throw new Error('Fixture mismatch');
    signal.throwIfAborted();
    await proxy.moduleInit([]);
    signal.throwIfAborted();
    const start = await proxy.wllamaStart();
    if (start.success !== true || start.version !== version || start.protocol !== 'dgdn-v1')
      throw new Error('Wrong WASM version or protocol');
    const capture = new Uint8Array(nativeSize);
    const events = [];
    let offset = 0;
    for (const [i, entry] of cases.entries()) {
      signal.throwIfAborted();
      const reply = await proxy.wllamaAction('dory_gdn', {_name: 'dgdn_req', frame: frames[i]});
      signal.throwIfAborted();
      if (reply._name !== 'dgdn_res' || reply.event !== completion(entry.request) ||
          !(reply.record instanceof Uint8Array)) throw new Error('Invalid CPU completion at ' + i);
      const size = checkCase(entry, reply.record, baseline.subarray(offset));
      if (size !== reply.record.length) throw new Error('Unexpected result length at ' + i);
      capture.set(reply.record, offset);
      offset += size;
      events.push(reply.event);
      progress(i + 1, reply.event);
    }
    if (offset !== nativeSize) throw new Error('Incomplete output');
    const outputHash = await sha256(capture);
    signal.throwIfAborted();
    return {events, version, inputHash, nativeHash, outputHash, bytes: offset};
  } finally {
    signal.removeEventListener('abort', stop);
    await stop();
  }
}
