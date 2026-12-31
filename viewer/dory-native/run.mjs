import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync, writeFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {gdnCases} from '../dory-gdn-fixture.mjs';

import {checkCase, completion, encodeCase as frame} from './wire.mjs';

export {checkCase};
export const encodeCase = request => Buffer.from(frame(request));

export function checkCapture(cases, trace, bytes) {
  if (cases.length !== 16) throw new RangeError('Expected exactly 16 GDN cases');
  const events = trace.split('\n').filter(line => line.endsWith(' completed'));
  if (events.length !== cases.length) throw new RangeError('Incomplete CPU placement trace');
  let offset = 0;
  for (const [i, entry] of cases.entries()) {
    const event = completion(entry.request);
    if (events[i] !== event) throw new RangeError('Wrong execution event for case ' + i);
    offset += checkCase(entry, bytes.subarray(offset));
  }
  if (offset !== bytes.length) throw new RangeError('Trailing native data');
}

function run() {
  const root = new URL('../../build/dory-stage/native/', import.meta.url);
  const cases = [...gdnCases()];
  const input = Buffer.concat(cases.map(({request}) => encodeCase(request)));
  const binary = fileURLToPath(new URL('dory-gdn', root));
  const child = spawnSync(binary, [], {input, timeout: 30000, killSignal: 'SIGKILL', maxBuffer: 16 * 1024 * 1024});
  if (child.error) throw child.error;
  const trace = child.stderr.toString();
  process.stderr.write(trace);
  if (child.status !== 0) throw new Error('Native GDN failed, exit ' + (child.signal ?? child.status));
  checkCapture(cases, trace, child.stdout);
  const hash = data => createHash('sha256').update(data).digest('hex');
  const digest = hash(child.stdout);
  const baseline = 'gdn-' + digest + '.bin';
  const file = new URL(baseline, root);
  if (!existsSync(file)) writeFileSync(file, child.stdout, {flag: 'wx', mode: 0o600});
  else if (hash(readFileSync(file)) !== digest) throw new RangeError('Corrupt previous baseline');
  console.log(JSON.stringify({cases: cases.length, backend: 'native-cpu', inputSha256: hash(input),
    baseline, bytes: child.stdout.length, sha256: digest}));
}

if (import.meta.main) run();
