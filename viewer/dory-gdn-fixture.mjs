// Synthetic GDN boundary only, derived from c7a2009 src/models/dory2.cpp:266-321.
// ggml dimension order, byte strides. Each invocation has one sequence and one snapshot.
const keys = 64, values = 32, heads = 96, updates = 3;
const groupSize = heads / 8;
const row = values * heads;
const stateSize = keys * row;

function layout(width, steps) {
  return {type: 'F32', ne: [width, heads, steps, 1], nb: [4, 4 * width, 4 * width * heads, 4 * width * heads * steps]};
}

export function gdnLayout(tokens) {
  const steps = updates * tokens;
  const outputBytes = 4 * row * steps;
  const packedBytes = outputBytes + 4 * stateSize;
  const state = {type: 'F32', ne: [keys, values, heads, 1], nb: [4, 4 * keys, 4 * keys * values, 4 * stateSize]};
  return {
    q: layout(keys, steps), k: layout(keys, steps), v: layout(values, steps),
    g: layout(1, steps), beta: layout(1, steps), state,
    packed: {type: 'F32', ne: [row, steps + keys, 1, 1], nb: [4, 4 * row, packedBytes, packedBytes]},
    output: layout(values, steps), nextState: {...state, offset: outputBytes},
    selected: {type: 'F32', ne: [values, heads, tokens, 1], offset: 4 * (updates - 1) * row,
      nb: [4, 4 * values, 4 * updates * row, outputBytes]},
  };
}

// Signs give unit-length synthetic Q/K rows. Restart the stream per logical token
// so a whole prompt and split prefill/decode receive identical values.
export function gdnInputs({slot, loop, start, tokens}) {
  const steps = updates * tokens;
  const q = new Float32Array(keys * heads * steps);
  const k = new Float32Array(q.length);
  const v = new Float32Array(row * steps);
  const g = new Float32Array(heads * steps);
  const beta = new Float32Array(g.length);
  for (let t = 0; t < tokens; t++) {
    let seed = 1 + (slot * 2 + loop) * 1024 + start + t;
    const random = () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return seed / 4294967296;
    };
    function repeatHeads(buffer, step) {
      for (let h = 0; h < heads; h += groupSize) {
        const base = (step * heads + h) * keys;
        for (let i = 0; i < keys; i++) buffer[base + i] = random() < 0.5 ? -0.125 : 0.125;
        for (let r = 1; r < groupSize; r++) buffer.copyWithin(base + r * keys, base, base + keys);
      }
    }
    const first = t * updates * keys * heads;
    repeatHeads(q, t * updates);
    for (let u = 0; u < updates; u++) {
      if (u) q.copyWithin(first + u * keys * heads, first, first + keys * heads);
      repeatHeads(k, t * updates + u);
      for (let h = 0; h < heads; h++) {
        const index = (t * updates + u) * heads + h;
        for (let j = 0; j < values; j++) v[index * values + j] = random() - 0.5;
        g[index] = u ? 0 : -random() / 4;
        beta[index] = 0.25 + random() / 2;
      }
    }
  }
  return {q, k, v, g, beta};
}

// Independent scalar reference, not a native or browser execution receipt.
export function referenceGdn({q, k, v, g, beta}, initial = new Float32Array(stateSize)) {
  const packed = new Float32Array(v.length + stateSize);
  const state = packed.subarray(v.length);
  state.set(initial);
  for (let n = 0; n < g.length; n++) {
    const decay = Math.exp(g[n]);
    const base = n * keys;
    for (let j = 0; j < values; j++) {
      const col = ((n % heads) * values + j) * keys;
      let prediction = 0;
      for (let i = 0; i < keys; i++) {
        state[col + i] *= decay;
        prediction += state[col + i] * k[base + i];
      }
      const delta = (v[n * values + j] - prediction) * beta[n];
      let score = 0;
      for (let i = 0; i < keys; i++) {
        state[col + i] += delta * k[base + i];
        score += state[col + i] * q[base + i];
      }
      packed[n * values + j] = score / Math.sqrt(keys);
    }
  }
  return packed;
}

// A backend owns its states. Send only request, never the expected result or carry.
// Reset A while B and C still have pending continuations to catch global resets.
export function* gdnCases() {
  const states = new Map();
  const schedule = [[0, 0], [1, 0], [2, 0], [0, 2], [0, 0], [1, 2], [2, 2], [0, 2]];
  for (const [slot, start] of schedule) {
    const tokens = start === 0 ? 2 : 1;
    for (const loop of [1, 2]) {
      const key = slot * 2 + loop;
      const inputs = gdnInputs({slot, loop, start, tokens});
      const layout = gdnLayout(tokens);
      const expected = referenceGdn(inputs, start === 0 ? undefined : states.get(key));
      states.set(key, expected.slice(layout.nextState.offset / 4));
      yield {
        request: {slot, loop, start, tokens, reset: start === 0 && loop === 1, inputs, layout},
        expected,
      };
    }
  }
}

export function compareGdn(reference, actual) {
  if (!(reference instanceof Float32Array) || !(actual instanceof Float32Array) ||
      ![1, 2].includes((reference.length - stateSize) / (updates * row)) ||
      actual.length !== reference.length) return {status: 'invalid-buffer'};
  for (let i = 0; i < reference.length; i++) {
    if (!Number.isFinite(reference[i]) || !Number.isFinite(actual[i]) ||
        Math.abs(reference[i] - actual[i]) > 1e-5 + 1e-4 * Math.abs(reference[i])) {
      return {status: 'diverged', index: i};
    }
  }
  return {status: 'within-tolerance'};
}
