// Offline comparison of synthetic prompt captures. Supply completed compute events only.
import {readFileSync} from 'node:fs';
import {doryBrowser} from './app/dory-browser.ts';

function validCapture(run) {
  return run?.modelSha256 === doryBrowser.model.sha256 &&
    typeof run.inputSha256 === 'string' && /^[a-f0-9]{64}$/.test(run.inputSha256) &&
    [1, 2, 3, 4].includes(run.loops) && run.attentionKV === 'last_loop' &&
    run.temperature === 0 && run.seed === 42 &&
    Array.isArray(run.tokens) && run.tokens.length > 0 && run.tokens.length <= 32 &&
    (run.finishReason === 'stop' || (run.finishReason === 'length' && run.tokens.length === 32)) &&
    run.tokens.every(id => Number.isSafeInteger(id) && id >= 0 && id < 131072);
}

// The pinned fork rejects rectangular GDN on WebGPU. A GPU request is not an execution.
export function browserPlacement(events, loops) {
  if (!Array.isArray(events) || ![1, 2, 3, 4].includes(loops)) return 'unverified';
  const recurrence = new Set();
  const gpuPhases = new Set();
  const rejectedPhases = new Set();
  for (const event of events) {
    if (!event || !Number.isSafeInteger(event.executions) || event.executions < 1 ||
        !['wasm-cpu', 'webgpu'].includes(event.backend) ||
        typeof event.op !== 'string' || !event.op.trim()) return 'unverified';
    if (event.op === 'GATED_DELTA_NET') {
      if (event.backend !== 'wasm-cpu') return 'unsupported';
      if (!Number.isInteger(event.loop) || event.loop < 1 || event.loop > loops ||
          !['prefill', 'decode'].includes(event.phase)) return 'unverified';
      recurrence.add(event.phase + event.loop);
      if (event.webgpuRejected === true) rejectedPhases.add(event.phase);
    }
    if (event.backend === 'webgpu') {
      if (!['MUL_MAT', 'SSM_CONV', 'FLASH_ATTN_EXT'].includes(event.op) ||
          !['prefill', 'decode'].includes(event.phase)) return 'unverified';
      gpuPhases.add(event.phase);
    }
  }
  if (recurrence.size !== loops * 2) return 'unverified';
  if (!gpuPhases.size) return 'wasm-cpu';
  // Match the worker's requireMixed gate after validating each recorded execution.
  return gpuPhases.size === 2 && rejectedPhases.size === 2 ? 'mixed' : 'unverified';
}

export function compareDory(cpu, gpu) {
  if (!validCapture(cpu) || !validCapture(gpu) || cpu.backend !== 'wasm-cpu' ||
      gpu.backend !== 'mixed' || cpu.loops !== gpu.loops || cpu.inputSha256 !== gpu.inputSha256 ||
      browserPlacement(cpu.placement, cpu.loops) !== cpu.backend ||
      browserPlacement(gpu.placement, gpu.loops) !== gpu.backend) {
    return {status: 'incomparable'};
  }
  for (let i = 0; i < Math.max(cpu.tokens.length, gpu.tokens.length); i++) {
    if (cpu.tokens[i] !== gpu.tokens[i]) return {status: 'diverged', index: i};
  }
  if (cpu.finishReason !== gpu.finishReason) return {status: 'different-stop'};
  return {status: 'equal', backend: gpu.backend, tokens: cpu.tokens.length};
}

if (import.meta.main) {
  let pair;
  try {
    pair = JSON.parse(readFileSync(0, 'utf8'));
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    pair = null;
  }
  const result = compareDory(pair?.cpu, pair?.gpu);
  console.log(JSON.stringify(result));
  if (result.status !== 'equal') process.exitCode = 1;
}
