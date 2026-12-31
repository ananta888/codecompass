import type {LoadModelParams} from '@wllama/wllama';

const model = Object.freeze({
  bytes: 2687700128,
  sha256: '432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d',
} as const);

// Configuration for one eventual model instance. No loader is exposed by this build.
const contextPerSlot = 1024;
const context = Object.freeze({
  n_parallel: 3,
  n_ctx: 3 * contextPerSlot,
  kv_unified: false,
  cache_type_k: 'f16',
  cache_type_v: 'f16',
  ctx_shift: false,
  n_ctx_checkpoints: 0,
  n_cache_reuse: 0,
  cache_idle_slots: false,
  n_batch: 128,
  n_ubatch: 128,
  n_threads: 1,
  rpc_workers: 0,
  reasoning: false,
} as const satisfies LoadModelParams);

type TurnBudget = {
  readonly role: 'planner' | 'creator' | 'verifier';
  readonly promptTokens: number;
  readonly maxTokens: number;
};

function slotFor(role: TurnBudget['role']) {
  switch (role) {
    case 'planner': return 0;
    case 'creator': return 1;
    case 'verifier': return 2;
    default: {
      role satisfies never;
      return undefined;
    }
  }
}

export const doryBrowser = Object.freeze({
  model,

  // 4.1.0 / 08c00f2 has no Dory2 graph, even on CPU. No device probe or download.
  preflight(signal: AbortSignal, loops: unknown = 2) {
    signal.throwIfAborted();
    if (loops !== 1 && loops !== 2 && loops !== 3 && loops !== 4) {
      return {status: 'invalid-loops'} as const;
    }
    return {
      status: 'unavailable',
      reason: 'missing-dory2-architecture',
      profile: {context, loops, attentionKV: 'last_loop'},
    } as const;
  },

  // Accept only the measured length and locally computed digest of the complete file.
  cacheKey(bytes: number, sha256: string) {
    return bytes === model.bytes && sha256 === model.sha256 ? 'sha256-' + model.sha256 : undefined;
  },

  // Count the fully rendered prompt with the Dory tokenizer, including special tokens.
  planTurn({role, promptTokens, maxTokens}: TurnBudget) {
    const slot = slotFor(role);
    if (slot === undefined) return {status: 'invalid-role'} as const;
    if (!Number.isSafeInteger(maxTokens) || maxTokens < 1 || maxTokens > 256 ||
        !Number.isSafeInteger(promptTokens) || promptTokens < 1 || promptTokens + maxTokens > contextPerSlot) {
      return {status: 'invalid-budget'} as const;
    }
    return {status: 'planned', id_slot: slot, cache_prompt: false, max_tokens: maxTokens} as const;
  },
});
