import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {test} from 'node:test';
import {gdnCases} from '../dory-gdn-fixture.mjs';
import {checkCapture, checkCase, encodeCase} from './run.mjs';

test('native input contains only coordinates and the five F32 operands across all 16 cases', () => {
  let total = 0;
  const hash = createHash('sha256');
  for (const {request} of gdnCases()) {
    const bytes = encodeCase(request);
    const {slot, loop, start, tokens, reset, inputs} = request;
    assert.deepEqual(Array.from(new Uint32Array(bytes.buffer, bytes.byteOffset, 5)),
      [slot, loop, start, tokens, Number(reset)]);
    let offset = 20;
    for (const field of [inputs.q, inputs.k, inputs.v, inputs.g, inputs.beta]) {
      assert.equal(bytes.readFloatLE(offset), field[0]);
      offset += field.byteLength;
      assert.equal(bytes.readFloatLE(offset - 4), field.at(-1));
    }
    assert.equal(bytes.length, offset);
    total += bytes.length;
    hash.update(bytes);
  }
  assert.equal(total, 16 * 20 + 72 * 96 * (64 + 64 + 32 + 2) * 4);
  assert.equal(hash.digest('hex'), '2131598d60cba761a2d57af5f615eea0336a833fa9f4224d2b6135b0c2a40c79');
});

function syntheticRecord({expected, request: {layout, tokens}}) {
  const fields = [layout.q, layout.k, layout.v, layout.g, layout.beta, layout.state,
    layout.packed, layout.output, layout.nextState, layout.selected];
  const header = new Uint32Array(fields.flatMap(t => [0, ...t.ne, ...t.nb, t.offset ?? 0]));
  const packed = Buffer.from(expected.buffer);
  const parts = [Buffer.from(header.buffer), packed, packed.subarray(24576, 36864)];
  if (tokens === 2) parts.push(packed.subarray(61440, 73728));
  return Buffer.concat(parts);
}

test('record reader rejects wrong strides, missing state, state drift and wrong update selection', () => {
  const entry = gdnCases().next().value;
  const bytes = syntheticRecord(entry);
  assert.equal(checkCase(entry, bytes), 400 + 860160 + 24576);
  assert.throws(() => checkCase(entry, bytes.subarray(0, 400 + 73728)), /Truncated/);
  for (const [offset, reason] of [[392, /layout for selected/], [400 + 860160 - 1, /comparison failed/],
    [bytes.length - 1, /selected update/]]) {
    const broken = Buffer.from(bytes);
    broken[offset] ^= 0x40;
    assert.throws(() => checkCase(entry, broken), reason);
  }
});

test('synthetic capture requires all 16 ordered CPU completions and exact framing', () => {
  const cases = [...gdnCases()];
  const bytes = Buffer.concat(cases.map(syntheticRecord));
  assert.equal(bytes.length, 13768960);
  const trace = cases.map(({request: r}) =>
    `CPU GATED_DELTA_NET slot=${r.slot} loop=${r.loop} start=${r.start} tokens=${r.tokens} reset=${+r.reset} completed`
  ).join('\n');
  checkCapture(cases, trace, bytes);
  assert.throws(() => checkCapture(cases, trace.slice(trace.indexOf('\n')), bytes), /Incomplete/);
  assert.throws(() => checkCapture(cases, trace.replace('CPU', 'WebGPU'), bytes), /execution event/);
  assert.throws(() => checkCapture(cases, trace.replace('reset=1', 'reset=0'), bytes), /execution event/);
  assert.throws(() => checkCapture(cases, trace, bytes.subarray(0, -4)), /Truncated/);
  assert.throws(() => checkCapture(cases, trace, Buffer.concat([bytes, Buffer.alloc(1)])), /Trailing/);
});
