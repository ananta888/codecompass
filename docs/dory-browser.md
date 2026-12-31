# Experimental Dory 2.0 in the CodeCompass viewer

Update after main `33f0a69f10f1b3bbcea9f5f5fc5647d1c7124f16` · see the
[measured CPU operator receipts](../viewer/dory-native/README.md),
[tiny CPU inference and ownership receipt](dory-browser-cpu-receipt.md) and
[separate full graph source](../viewer/dory-native/full/README.md).
The original investigation below describes the stock runtime.

31 December 2026 · source investigation on main `435956bc59262d17759bbc47bf69cddb87aeed73`. **Model acquisition remains gated.** The stock browser runtime cannot load Dory. The isolated CPU operator results below do not qualify full-model inference.

## Implementation plan and maintained TODO

- [x] Trace the actual chat, build, server, adapters, runtime revision and upstream operator support. Check the weight identity against public LFS metadata only.
- [x] Add a standalone, synchronous provider preflight and independent source tests. Keep R19, Qwen, local server, hosted routes, packages and generated assets unchanged.
- [x] Pin the rectangular GDN input and output layouts. Add a deterministic scalar reference, role schedule and placement checks.
- [x] Build the isolated wllama operator worker and compare all 16 cases against the native and scalar references on Chromium and Firefox.
- [x] Prepare the isolated full-model source, file and cache controls, synthetic GGUF and placement checks.
- [x] Run native and WASM CPU tiny inference at all four loop counts. ROOT86526 verified isolated networking and two-tab Stop and takeover in both browsers.
- [x] Check [DMix identity, license and provenance](dory-browser-cpu-receipt.md#rights-and-provenance) from pinned metadata. The newer file with the same name has a different digest.
- [ ] Schedule synthetic wasm32 seek and heap growth gates. After ROOT approval, verify one physical DMix file and use file-only loading. Schedule mixed GPU work separately.
- [ ] Add verified local selection, opt-in acquisition, cache, progress, stop, unload and deletion. Connect an experimental chat option only to a validated backend. Run the real viewer matrix and record results here before enabling it. ROOT owns commit, push and deployment.

## Findings and design constraints

### What ships

- [Chat](../viewer/app/chat.ts) selects Browser-Qwen with an empty remote provider. Hosted startup can select community chat. The local-only Dory option calls [Dory](../viewer/app/dory.ts) on loopback. Keep that option separate. Never pass an unknown Dory model through `ensureQwen` (its default branch loads Qwen) or the hosted fallback logic. A failed Dory selection must remain local and unavailable across reloads. Offer an explicit switch to Browser-Qwen with a fresh question, never replay a turn.
- [Runner](../viewer/app/runner.ts) loads a local File, one thread, 1,024 context, batches of 128 and `n_gpu_layers: 0`. It rewrites Qwen's tied output, which does not apply to Dory. [Build](../viewer/build.mjs) embeds the main WASM, changes the module worker to a classic worker for opaque file origins and packages Qwen adapters. Leave those paths alone.
- [Server](../viewer/serve_dory.py), [server flags](../scripts/lean_role_server.py), [slot client](../codecompass_slice/lean_slots.py) and [prior experiments](lean-dory.md) provide a native reference only. They use five slots, F16 KV, non-thinking ChatML ending in `<think></think>`, no context shift, two loops and last-loop attention. The [overlay catalog](lean-overlays.md) contains 85 rank-four first-layer key adapters for five tasks. Verified ZIP SHA-256 `1b052e1c37c9233263e716df20d2e75e16d811f2302ce893f8864e3496c69ec2` and entry count, without loading adapters. Start with base weights. Later require the pinned bundle, manifest, exact base, role and tensor match, notices and per-call LoRA isolation. Never apply Qwen adapters.

### Compatibility evidence

1. [wllama 4.1.0 tree](https://api.github.com/repos/ngxson/wllama/git/trees/334dd6b449006215d73f6597d35143a486aac088) points to llama.cpp `08c00f2becc85024ef5cb4d705e402bf9a65b0a0`. Local JS and WASM identify `b13358-08c00f2`. WASM SHA-256 is `4479bbad00e1d88b434c846313ceac3e47b4fb96107e691546e78ea3d99f62f5`. Neither its [architecture table](https://github.com/ggml-org/llama.cpp/blob/08c00f2becc85024ef5cb4d705e402bf9a65b0a0/src/llama-arch.cpp) nor the [newer gitlink](https://api.github.com/repos/ngxson/wllama/git/trees/dcf826bae22d5ace9971b0f18f3e8ffc2aa1dc96) at [fd36a77](https://github.com/ggml-org/llama.cpp/blob/fd36a77cf9f29abaabf0ab43dbd0667110077e15/src/llama-arch.cpp) registers dory2. Both ggml.c implementations of `ggml_gated_delta_net_impl` require square state. CPU-only flags cannot add this architecture. [PR 32766](https://github.com/ggml-org/llama.cpp/pull/32766) is draft and [32765](https://github.com/ggml-org/llama.cpp/pull/32765) is open at inspection.
2. [NVIDIA](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF) pins `c7a2009584dce855eb7dece379010e89f1ceb521`. Its [graph](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/models/dory2.cpp#L266-L327) uses convolution, repeated heads, padding, a [delta net](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/models/delta-net-base.cpp#L8-L48) and state copy. [Config](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16/blob/ce8aed8438f7c3a6987c39e6fe1f75744dbc2d36/config.json) gives 64 key × 32 value dimensions, 96 value heads and three Householder updates. The fork's [backend guard](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/ggml/src/ggml-backend.cpp#L1042-L1052) permits rectangular GDN only on CPU, CUDA and Metal for registered devices. [WGSL](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/ggml/src/ggml-webgpu/wgsl-shaders/gated_delta_net.wgsl#L113) indexes square state. Keep the guard intact. [PR 32765](https://github.com/ggml-org/llama.cpp/pull/32765) explicitly requires other backends to reject this shape so the scheduler can use CPU. WebGPU availability and square GDN support cannot establish Dory acceleration.
3. [wllama glue](https://github.com/ngxson/wllama/blob/4.1.0/cpp/wllama-context.h#L1083-L1093) parses typed overrides but does not append the empty key required by [common.cpp](https://github.com/ggml-org/llama.cpp/blob/08c00f2becc85024ef5cb4d705e402bf9a65b0a0/common/common.cpp#L1713-L1718). The native CLI appends it in arg.cpp. Fix the custom C++ bridge and verify the effective graph before use. Send `dory2.num_loops=int:N` and `dory2.recurrent_kv_cache_mode=str:last_loop` at load. Reload serially on changes. Never emulate loops by repeating a prompt. Only recurrent attention KV is shared across loops. GDP and convolution state grow with loop count.
4. [WebGPU](https://github.com/ggml-org/llama.cpp/blob/08c00f2becc85024ef5cb4d705e402bf9a65b0a0/ggml/src/ggml-webgpu/ggml-webgpu.cpp#L5244-L5283) has F32-input matmul paths for Q2_K, Q4_K, Q5_K, Q6_K and several IQ formats. [DMix](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/README.md) includes 156 two-bit conditioning matrices. Audit the actual GGUF tensor inventory, operation types and placement after approval. Filename and nominal quantization alone cannot certify support.

### Provider boundary

[Preflight](../viewer/app/dory-browser.ts) accepts a stop signal and an integer loop count from 1 to 4, default 2. A valid plan still returns `unavailable`. There is no ready state, download, cache write, inference call or alternate route. The cache helper compares two measured values. It cannot authenticate bytes by itself. Turn planning accepts only role and token counts. It cannot tokenize, isolate real state or sanitize prompt text.

- Use the existing trio indices from `Chat.prepareExplanation`. Map Ananta (planner 0), Infinity (creator 1) and Luna (verifier 3) to private slots 0, 1 and 2. Reject critic and finalizer until independently isolated. Keep one read-only base allocation and serialize turns. For the first trial use `n_parallel=3`, `kv_unified=false`, 3,072 total tokens, up to 256 generated within each 1,024-token slot. Count the complete rendered prompt with the real tokenizer. Refuse overflow. Verify actual context per sequence and allocation counts.
- [Raw completion types](https://github.com/ngxson/wllama/blob/4.1.0/src/types/oai-compat.ts#L247-L268) lack slot selection. [wllama creates a server task directly](https://github.com/ngxson/wllama/blob/4.1.0/cpp/wllama-context.h#L617-L681) without assigning `task.id_slot`. Expose and enforce typed slot selection, ack, erase and cancellation in the custom bridge. Do not rely on extra JSON fields, save/restore or `cache_prompt=false` for isolation. Reset KV, GDP, convolution, sampler, adapter and output state on abort, role reset, prompt change or error. Destroy the instance if erasure cannot be confirmed.
- [Device limits](https://github.com/ggml-org/llama.cpp/blob/08c00f2becc85024ef5cb4d705e402bf9a65b0a0/ggml/src/ggml-webgpu/ggml-webgpu.cpp#L4844-L4850) are not free VRAM. Require secure-context worker WebGPU, a real hardware adapter and device, `shader-f16`, JSPI and relaxed SIMD for the main GPU build. Check actual tensor and scratch sizes against storage binding, buffer, binding count and workgroup limits. A single bound tensor may fail even when total RAM looks sufficient. Record allocations, CPU GDN completion, device rejection and any other completed GPU math separately. API presence, `n_gpu_layers` and device names are insufficient.
- For unsupported GPU, offer a verified WASM CPU path with zero GPU layers, SIMD, exception handling and compatible worker features. Firefox without JSPI can use the main CPU path with relaxed SIMD. Bundle any required compat assets locally. Never use CDN compatibility mode. [wllama memory](https://github.com/ngxson/wllama/blob/4.1.0/README-dev.md#L102-L127) is limited to 4 GiB per wasm32 instance. The weight file is about 2.50 GiB before runtime, staging, scratch, KV and per-loop recurrent states. Start single-threaded, no RPC, batch 128. Check memory headroom separately from storage quota. Reject unsafe fits and gracefully stop on OOM or device loss. Never retry a private prompt automatically.

### Acquisition, privacy and stop behavior to implement

- Only [the pinned DMix file](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/Nemotron-Labs-Dory2.0-4B-2.7G-DMix-Q4_K_M.gguf) from revision `f63c59bb64da9bc27dfa323496fd144d0b17c906` is eligible. LFS metadata specifies **2,687,700,128 bytes** and SHA-256 `432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d`. Preserve the model license and NOTICE. Accept an explicit local file selection for offline use. The [host policy](../deploy/meet_gateway/web.py) excludes HF and its redirects and currently serves HTML for unknown paths. Use a fixed same-origin static object on existing infrastructure only after ROOT confirms distribution, capacity and no spend. No arbitrary URL, proxy, redirects, referrer, credentials or background fetch. Show source, size, storage implications and consent first.
- For the current single-file experiment use **Use file once** only. The following cache design applies to a later visitor flow with one persistent destination. Precheck quota, lock the digest across tabs and stream bounded chunks through the existing noble SHA-256 dependency into temporary OPFS storage. Cap bytes even without Content-Length. Publish only after length and digest match. Recheck bytes before reuse. Clear partial, corrupt and stale entries. Use a single digest key across roles and loops. wllama's [default URL key](https://github.com/ngxson/wllama/blob/4.1.0/src/cache-manager.ts#L124-L131) alone is insufficient. Offer file-only operation where persistent storage fails. Avoid a whole-file ArrayBuffer.
- Keep prompts, source, outputs and states in memory. Disable network speech, Meet forwarding, remote tools, logging of content and history transfer for this route. Escape special tokens in all untrusted fields. Test hostile evidence containing ChatML boundaries, URLs and routing instructions. Inspect requests with synthetic markers and verify local inference offline.
- Provide download bytes, verification, load, backend and generation progress. Create the controller before any work. Bind stop, unload, page hide and deadlines to the active generation ID. Cancel reads/writes and queued work, ignore stale progress/tokens, erase state and await worker exit before reuse. [Completion cancellation](https://github.com/ngxson/wllama/blob/4.1.0/src/wllama.ts#L1859-L1924) polls between chunks. Add bounded worker termination for stuck load/prefill/decode. Release GPU buffers and blob URLs. Unload keeps verified storage, delete removes it.

## First acceptance · no weights

[Fixture](../viewer/dory-gdn-fixture.mjs) and [tests](../viewer/check-dory-gdn.mjs) use the pinned graph and config above. Exercise one recurrent GDP layer at the GDN boundary. The first shared layer is physical 14, virtual 14 and 38 for the first two passes. The second pass has distinct synthetic inputs and persistent state. This isolates the operator and omits the learned projections, loop conditioning, convolution and attention. Those still need end-to-end testing.

Every tensor is F32. Shapes use ggml axis order, strides and offsets are bytes. One sequence, one snapshot, no replay. Let T be 2 for prefill or 1 for continued decode and U = 3T. Repeat each of 8 key heads 12 times. Repeat Q across updates, use distinct K/V and beta, and pad the scalar decay gate with two zeros after each first update.

| Tensor | Shape | Byte strides | Offset |
| --- | --- | --- | --- |
| Q, K | 64 × 96 × U × 1 | 4, 256, 24576, 24576U | 0 |
| V, raw output | 32 × 96 × U × 1 | 4, 128, 12288, 12288U | 0 |
| Gate, beta | 1 × 96 × U × 1 | 4, 4, 384, 384U | 0 |
| State in / out | 64 × 32 × 96 × 1 | 4, 256, 8192, 786432 | 0 / 12288U |
| Selected output | 32 × 96 × T × 1 | 4, 128, 36864, 12288U | 24576 |

The [CPU operator](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/ggml/src/ggml-cpu/ops.cpp#L11325-L11476) scales by 1/√64. The packed result is 3072 × (U + 64) floats. Check all updates, the strided third-update view and every final state element. The reference uses JavaScript arithmetic and F32 storage. See the CPU results below. GPU-requested placement remains pending.

### Run after ROOT allocates the slot

1. Replay `gdnCases()` in order, first through a pinned native ggml CPU harness, then browser WASM CPU, then a WebGPU-requested browser run if available. Only send `request` to each harness. Capture the effective tensor types, extents and strides, packed F32 result, selected view, observed role, virtual layer, reset acknowledgment and operator placement for every invocation. Retain the native outputs as the comparison baseline. No model, source text or keys are needed.
2. Keep six independent states for Ananta, Infinity and Luna across two loops. Reset both loops of the indicated slot on `reset`. Prefill A, B and C, continue A, reset and prefill A again while B and C remain live, then continue B, C and A. Compare all 16 calls with fresh runs. Never feed expected state back to the backend. A global reset, shared loop history or cross-role carry must fail.
3. Use `compareGdn(reference, actual)` on the JavaScript reference versus native, then each browser result versus native. A provisional absolute tolerance of 1e-5 plus 1e-4 times the reference magnitude allows F32 accumulation order differences. Reject nonfinite or incomplete buffers, mismatched views, silent skips and missing traces. Record the first failing index and investigate any drift. Require a real CPU completion after WebGPU refuses the rectangular op. A skipped backend test alone is inconclusive.
4. Save the original backend trace locally. For `browserPlacement(events, loops)`, summarize completed rectangular GDN events as `op=GATED_DELTA_NET`, `backend=wasm-cpu`, positive integer `executions`, one-based `loop` and `phase=prefill` or `decode`. Include every pass in both phases. Report CPU when only CPU executes. A separate completed WebGPU math witness (`MUL_MAT`, `SSM_CONV` or `FLASH_ATTN_EXT`, `backend=webgpu`, positive `executions`) permits **mixed**. Exclude transfers and requests. The isolated GDN alone should remain CPU. A rectangular GPU dispatch violates this pin. The checker cannot authenticate a trace or measure placement on its own.

| Target | Required placement evidence | Actual measurement |
| --- | --- | --- |
| Native CPU | CPU rectangular kernel completed | ROOT44634 · 16/16 |
| Browser WASM CPU | CPU rectangular kernel completed | ROOT46324 · Chromium 151 and Firefox 153 each 16/16 |
| Browser requesting WebGPU | WebGPU rejection and CPU completion, optional separate GPU work | pending |

## Serial resources and subsequent acceptance

Reuse the [pinned SDK and isolated build inputs](../viewer/dory-native/full/README.md).
Keep the WASM, wrapper, patches and version check matched. Do not replace the Qwen artifact.

1. The synthetic CPU graph passed. Follow the [remaining memory and GPU checks](dory-browser-cpu-receipt.md#pending-memory-and-gpu-checks). Preserve the single-origin network isolation.
2. Only after separate approval for the pinned model, run the exact native CPU reference, then one browser backend at a time. Use identical public synthetic prompt bytes and tokens, no adapters, fixed seed 42, greedy decoding, 32-token cap and last-loop KV. Start at two loops, repeat at 1, 3 and 4. Check effective loop count, EOS, finite logits, top token and first divergence. Compare cold A, B with a distinct marker, C, then A again against clean per-role baselines. Repeat after cancellation, adapter changes, corrupt cache, quota denial and device loss.
3. For each completed browser CPU/mixed pair, run `node viewer/compare-dory.mjs < pair.json` locally. Provide `cpu` and `gpu` records with `backend` (`wasm-cpu` and `mixed` respectively), `placement` (see above), `modelSha256`, `inputSha256` (hash of the same serialized input tokens, role and settings), `loops`, `attentionKV` (`last_loop`), `temperature` (0), `seed` (42), `finishReason` (`stop` or `length` at the 32-token cap) and generated token IDs in `tokens`. The tool flags incomparable runs and the first differing index including early termination. Validate backend traces independently. Inspect any difference against CPU logits before release. No full-WebGPU run is eligible with this pin.
4. Use the actual hosted candidate at `/codecompass/` and standalone `viewer/dist/index.html`. Follow **⚙ KI → experimental browser route → Erweiterte Einstellungen → Modell → Fertig → Rolle → Fragen → Stopp → Entladen**. Verify reload, offline cache reuse, explicit deletion and no outgoing data. Regress R19 defaults, both Qwens and the separate server option. Record OS, browser build, adapter, driver, features, limits, verified placement, peak memory, cold/warm timing and cancellation evidence locally. Leave unsupported cells marked with their reason.

| Physical target | Chrome GPU requested / CPU | Firefox GPU requested / CPU | Evidence |
| --- | --- | --- | --- |
| AMD Radeon 780M, shared RAM | pending / pending | pending / pending | none |
| NVIDIA RTX, record exact model and VRAM | pending / pending | pending / pending | none |
| Android, record handset and SoC | pending / pending | pending / pending | none |
| Fairphone, record model, Android and RAM | pending / pending | pending / pending | none |

## Lightweight verification

Run from the repository root with Node 24 and the existing viewer dependencies.

```sh
node --max-old-space-size=64 --test --test-concurrency=1 viewer/check-dory-browser.mjs viewer/check-dory-gdn.mjs
viewer/node_modules/.bin/tsc --noEmit --strict --skipLibCheck --target ES2022 --module ESNext --moduleResolution bundler viewer/app/dory-browser.ts
```

All 14 Node tests passed with synthetic inputs. They exercise planning, rejection, the JavaScript reference and comparison logic only. A static TypeScript import traversal from `viewer/app/main.ts` reached the current chat, Qwen runner and loopback Dory client and excluded the new provider. Parsing the Angular templates also confirmed the KI settings button, chat component, Qwen choices and local-only server Dory option. The rendered entry point and real CPU/GPU output comparison remain pending.
