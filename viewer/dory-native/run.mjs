import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync, writeFileSync} from 'node:fs';
import {endianness} from 'node:os';
import {fileURLToPath} from 'node:url';
import {compareGdn, gdnCases} from '../dory-gdn-fixture.mjs';

const names = ['q', 'k', 'v', 'g', 'beta', 'state', 'packed', 'output', 'nextState', 'selected'];
const words = 10; // F32 type tag, ne[4], nb[4], absolute view offset
const headerBytes = names.length * words * 4;

export function encodeCase({slot, loop, start, tokens, reset, inputs}) {
  if (endianness() !== 'LE') throw new RangeError('Fixture requires little-endian F32');
  const header = new Uint32Array([slot, loop, start, tokens, Number(reset)]);
  return Buffer.concat([header, inputs.q, inputs.k, inputs.v, inputs.g, inputs.beta]
    .map(field => Buffer.from(field.buffer, field.byteOffset, field.byteLength)));
}

// Consume one native record. Check both the full state and ggml's materialized third updates.
export function checkCase({request, expected}, bytes) {
  const {layout, tokens} = request;
  const rowBytes = layout.output.nb[2];
  const size = headerBytes + expected.byteLength + tokens * rowBytes;
  if (bytes.length < size) throw new RangeError('Truncated native record');
  for (const [index, name] of names.entries()) {
    const field = layout[name];
    const spec = [0, ...field.ne, ...field.nb, field.offset ?? 0];
    for (const [i, value] of spec.entries()) {
      if (bytes.readUInt32LE(4 * (index * words + i)) !== value)
        throw new RangeError('Wrong tensor layout for ' + name + ' at word ' + i);
    }
  }
  const packed = bytes.subarray(headerBytes, headerBytes + expected.byteLength);
  const actual = new Float32Array(packed.buffer, packed.byteOffset, expected.length);
  const result = compareGdn(expected, actual);
  if (result.status !== 'within-tolerance')
    throw new RangeError('GDN comparison failed ' + JSON.stringify(result));
  for (let t = 0; t < tokens; t++) {
    const src = layout.selected.offset + t * layout.selected.nb[2];
    const dst = headerBytes + packed.length + t * rowBytes;
    if (!packed.subarray(src, src + rowBytes).equals(bytes.subarray(dst, dst + rowBytes)))
      throw new RangeError('Wrong selected update for token ' + t);
  }
  return size;
}

export function checkCapture(cases, trace, bytes) {
  if (cases.length !== 16) throw new RangeError('Expected exactly 16 GDN cases');
  const events = trace.split('\n').filter(line => line.endsWith(' completed'));
  if (events.length !== cases.length) throw new RangeError('Incomplete CPU placement trace');
  let offset = 0;
  for (const [i, entry] of cases.entries()) {
    const {slot, loop, start, tokens, reset} = entry.request;
    const event = `CPU GATED_DELTA_NET slot=${slot} loop=${loop} start=${start} tokens=${tokens} reset=${Number(reset)} completed`;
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
