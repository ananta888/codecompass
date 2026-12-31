// Feed the JSON array displayed by the lab after a tiny run. Native input is JSONL.
import {readFileSync} from 'node:fs';

export function nativeTiny(native, fixture, loops) {
  if (![1,2,3,4].includes(loops) || fixture.loops !== loops || native.length !== 8 ||
      fixture.samples?.length !== 6 || !['c7a2009-full-v1-cpu','c7a2009-full-v1-webgpu'].includes(fixture.version))
    throw new Error('Incompatible tiny runs');
  for (const [i, ref] of native.entries()) {
    const sample = fixture.samples[i % 6];
    const id = Math.floor(i / 2) % 3, step = i % 2;
    if (sample.slot !== id || ref.slot !== id || ref.step !== step || sample.step !== step ||
        !Number.isInteger(ref.token) || ref.token !== sample.token || sample.logits.length !== 260 ||
        ref.logits.length !== 260 || ref.prompt.length !== 5 ||
        JSON.stringify(ref.prompt) !== JSON.stringify(sample.prompt))
      throw new Error('Mismatched tiny role or token at ' + i);
    for (let k = 0; k < 260; ++k) {
      const expected = ref.logits[k], actual = sample.logits[k];
      if (!Number.isFinite(expected) || !Number.isFinite(actual) ||
          Math.abs(actual - expected) > 1e-5 + 1e-4 * Math.abs(expected))
        throw new Error('Logit divergence at step ' + i + ', index ' + k);
    }
  }
}

if (import.meta.main) {
  const native = readFileSync(process.argv[2], 'utf8').trim().split('\n').map(line => JSON.parse(line));
  const logs = JSON.parse(readFileSync(0,'utf8'));
  nativeTiny(native, logs.at(-1), Number(process.argv[3]));
  console.log('Tiny prefill, continuation and reset match native');
}
