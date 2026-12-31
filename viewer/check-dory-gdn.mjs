import assert from 'node:assert/strict';
import {test} from 'node:test';
import {compareGdn, gdnCases, gdnInputs, gdnLayout, referenceGdn} from './dory-gdn-fixture.mjs';

// Keep failure diagnostics bounded even when every state element differs.
function assertSameValues(actual, expected) {
  assert.equal(actual.length, expected.length);
  const mismatch = actual.findIndex((value, i) => value !== expected[i]);
  assert.equal(mismatch, -1, 'First differing F32 index ' + mismatch);
}

test('two tokens produce six scalar-gated updates and a strided last-update view', () => {
  const layout = gdnLayout(2);
  const input = gdnInputs({slot: 0, loop: 1, start: 0, tokens: 2});
  for (const [name, width] of [['q', 64], ['k', 64], ['v', 32], ['g', 1], ['beta', 1]]) {
    assert.ok(input[name] instanceof Float32Array);
    assert.deepEqual(layout[name].ne, [width, 96, 6, 1]);
    assert.deepEqual(layout[name].nb, [4, 4 * width, 384 * width, input[name].byteLength]);
  }
  assert.deepEqual(layout.state, {type: 'F32', ne: [64, 32, 96, 1], nb: [4, 256, 8192, 786432]});
  assert.deepEqual(layout.packed, {type: 'F32', ne: [3072, 70, 1, 1], nb: [4, 12288, 860160, 860160]});
  assert.deepEqual(layout.selected, {type: 'F32', ne: [32, 96, 2, 1], offset: 24576, nb: [4, 128, 36864, 73728]});
  assert.equal(layout.nextState.offset, 73728);
  assertSameValues(input.q.subarray(0, 6144), input.q.subarray(12288, 18432));
  assertSameValues(input.k.subarray(0, 64), input.k.subarray(704, 768));
  assert.notDeepEqual(input.k.slice(0, 64), input.k.slice(768, 832));
  assert.ok(input.g[0] < 0 && input.g[288] < 0);
  assertSameValues(input.g.subarray(96, 288), new Float32Array(192));
});

test('the last key of the last value head survives decay, update, scaling and state packing', () => {
  const inputs = gdnInputs({slot: 0, loop: 1, start: 0, tokens: 1});
  for (const field of Object.values(inputs)) field.fill(0);
  const state = new Float32Array(196608);
  state[state.length - 1] = 8;
  inputs.g[95] = Math.log(0.5);
  inputs.k[inputs.k.length - 1] = 1;
  inputs.q[inputs.q.length - 1] = 1;
  inputs.v[inputs.v.length - 1] = 6;
  inputs.beta[inputs.beta.length - 1] = 0.5;
  const result = referenceGdn(inputs, state);
  assert.equal(result.length, 9216 + 196608);
  assert.equal(result[9215], 0.625);
  assert.equal(result.at(-1), 5);
  assert.equal(state.at(-1), 8);
  assert.equal(result[9216], 0);
});

test('interleaved continuations and a planner reset match fresh three-token runs for both loops', () => {
  const seen = [];
  const firstScores = new Map();
  for (const {request, expected} of gdnCases()) {
    const {slot, loop, start, reset} = request;
    if (reset) seen.push('reset-' + slot);
    if (!start) {
      const key = slot + '/' + loop;
      if (firstScores.has(key)) assertSameValues(expected, firstScores.get(key));
      firstScores.set(key, expected);
      continue;
    }
    const full = referenceGdn(gdnInputs({slot, loop, start: 0, tokens: 3}));
    assertSameValues(expected, full.subarray(18432));
    seen.push(slot + '/' + loop);
  }
  assert.equal(new Set([...firstScores.values()].map(result => result[0])).size, 6);
  assert.deepEqual(seen, ['reset-0', 'reset-1', 'reset-2', '0/1', '0/2', 'reset-0', '1/1', '1/2', '2/1', '2/2', '0/1', '0/2']);
});

test('comparison includes all state bytes and rejects nonfinite or truncated captures', () => {
  const reference = new Float32Array(9216 + 196608);
  const capture = reference.slice();
  capture[0] = 1e-6;
  assert.equal(compareGdn(reference, capture).status, 'within-tolerance');
  capture[capture.length - 1] = 0.125;
  assert.deepEqual(compareGdn(reference, capture), {status: 'diverged', index: 205823});
  capture[0] = NaN;
  assert.deepEqual(compareGdn(reference, capture), {status: 'diverged', index: 0});
  assert.equal(compareGdn(reference, capture.subarray(0, 9216)).status, 'invalid-buffer');
  assert.equal(compareGdn(reference.subarray(0, 9216), capture.subarray(0, 9216)).status, 'invalid-buffer');
});
