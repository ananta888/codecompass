# Dory tiny CPU receipt and remaining gates

31 December 2026 · CodeCompass main `33f0a69f10f1b3bbcea9f5f5fc5647d1c7124f16`
plus the isolated [full graph source](../viewer/dory-native/full/README.md).
This receipt updates the build-time status in that frozen guide. The earlier
[operator receipts](../viewer/dory-native/README.md) remain separate.

**Passed on the synthetic graph** — native CPU, browser WASM CPU, same-origin
ownership and cancellation while loading. **Unverified** — 4B inference,
language quality, real-file memory fit, WebGPU execution and the 3D viewer.
R19, Qwen and the production Dory gate are unchanged.

## CPU evidence

- ROOT48383 built all 80 native objects. Each loop count produced eight
  records, prefill and continuation for slots 0/1/2/0. All 260 logits per
  record were finite and the final slot 0 pair repeated exactly. ROOT97523
  passed 8/8 source checks.
- ROOT83452 built the CPU module with the existing Emscripten 4.0.20 image.
  ROOT78555 used **Test tiny graph** on the
  [isolated lab page](../viewer/dory-native/full/index.html) at
  `http://127.0.0.1:17432/` in Chromium and Firefox. Both passed and
  unloaded at 2, 1, 3 and 4 loops. The initial Firefox route-count
  assertion failed after numerical success. See the independent check below.
- Each saved browser trace has two memory reports and six clean samples.
  The worker also checked interleaved continuations, including an A reset
  while B and C held live state. The offline comparator reuses the first
  browser pair for the native A repeat. It compares all 260 logits with
  `1e-5 + 1e-4 * abs(reference)` tolerance, prompt IDs and exact top tokens.
  Chromium and Firefox JSON bytes matched for each loop count. Recorded
  rectangular GDN events were CPU only, one per pass in each phase.

| Loops | Virtual layers | Context bytes | Compute bytes | Max absolute logit difference vs native |
| --- | ---: | ---: | ---: | ---: |
| 2 | 5 | 523,776 | 1,374,432 | 2.406482e-7 |
| 1 | 3 | 458,496 | 1,308,384 | 1.490335e-6 |
| 3 | 7 | 589,056 | 1,374,432 | 7.747678e-7 |
| 4 | 9 | 654,336 | 1,374,432 | 1.792256e-7 |

Estimated and allocated reports agreed. All eight captures show 460,672
weight bytes, three slots, last-loop attention and a 134,217,728-byte WASM
heap. The extra 65,280 context bytes per pass match the tiny GDP and
convolution layout. This test never exercised heap growth.

### Network and ownership

ROOT86526 exited zero in an isolated user and network namespace with only
loopback, no default route and a firewall permitting only TCP 17432. IPv4
and IPv6 drop counters were zero. The server recorded exactly 18 completed
responses per browser in the four-loop run. These are origin observations.
Playwright's earlier Firefox route handler saw five of the six distinct
paths. The missing path and mechanism were not established. Keep routing,
the origin audit and independent egress enforcement on future runs.

| Local GET | Bytes per response | Responses per four-run session |
| --- | ---: | ---: |
| `/` (index.html) | 1,466 | 1 |
| `/page.js` | 5,239 | 1 |
| `/worker.js` | 19,028 | 4 |
| `/dory.mjs` | 85,478 | 4 |
| `/dory.wasm` | 3,203,363 | 4 |
| `/tiny.gguf` | 470,848 | 4 |

In separate contention runs on both browsers, ROOT held the first
`tiny.gguf` response. The page held `codecompass:dory:owner` and its worker
held `codecompass:dory:resident`. The follower was rejected. **Stop and unload**
released both locks. An explicit retry in the follower succeeded with no
stale output. Each run saw 12 requests and one intended abort. This covers
two tabs sharing one origin and browser storage partition. It leaves idle
4B ownership, cancellation inside prefill or decode, crash recovery and
other origins untested. The network and race results are ROOT's observations.
The saved JSON permits independent numerical replay only.

### SHA-256 and read-only replay

Paths below are relative to the ignored `build/dory-stage/full-cpu` directory.
The browser digest in each row applies to both named browser files.

| Item | SHA-256 |
| --- | --- |
| `out-native/dory` | `b539c2a63f972242847fbc6e51c94ca5ab239466dd44c340275aa1066b9d3c0f` |
| `tiny.gguf` | `739ded305da23de74aec08f3469045df1603bbbd52691fc28092058dee9b074c` |
| `site-cpu/dory.wasm` | `9c8d9efdd56a84f4cca019fca2b5a271a34b6515a5e3d83ffe6f6ef5d5c26f46` |
| Six-file manifest below | `1512113da311b8214b4f4bc92815b3f82e138cf62cda73f2e5cd3c6bad74556e` |
| `ref-2.jsonl` | `7511a1affcd59f89afee4841412ecdf782751dea5cdc000bf35affbe0e95bb57` |
| `ref-1.jsonl` | `595ff59c39e2226b61d19e5147fb9aed179aa9ad9c5ab9c06699701c9d2ebc77` |
| `ref-3.jsonl` | `d095644d544e173cdecbdde1f80b1c5131d9ca44407e9957082bd34b01387b53` |
| `ref-4.jsonl` | `390adece359cbb86896f9095f7eaf3bf10ef72277a9a16d4b2bd8c2ee1ef6615` |
| `browser-{chromium,firefox}-2.json` | `14559167d655713c319b136d0dd7c476b6dc61392cd8d282fd8bc33efe829f2f` |
| `browser-{chromium,firefox}-1.json` | `610bb5ec53ed22961c60c64c03ab5a1114e4f90d42b5c6bc33cf117af34f6891` |
| `browser-{chromium,firefox}-3.json` | `7160bd46fcb3ea80521518558598c6f84b7d0d5bfe5b6640ec1ade8f2d88f30e` |
| `browser-{chromium,firefox}-4.json` | `84b957798450c24fb55600f7524cfa72ba106fee181c7b0b106608f87944e402` |

From repository root, no browser, SDK or model needed.

```bash
set -euo pipefail
lab=viewer/dory-native/full
dir=build/dory-stage/full-cpu
bash "$lab/verify-stage.sh"
(cd "$dir" && sha256sum out-native/dory tiny.gguf site-cpu/dory.wasm ref-*.jsonl browser-*.json)
(cd "$dir/site-cpu" && sha256sum dory.mjs dory.wasm index.html page.js tiny.gguf worker.js | sha256sum)
for n in 2 1 3 4; do
  cmp "$dir/browser-chromium-$n.json" "$dir/browser-firefox-$n.json"
  for browser in chromium firefox; do
    node --max-old-space-size=64 "$lab/compare-tiny.mjs" "$dir/ref-$n.jsonl" "$n" \
      < "$dir/browser-$browser-$n.json"
  done
done
```

## One physical DMix file, pending ROOT clearance

The [pinned repository tree](https://huggingface.co/api/models/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/tree/f63c59bb64da9bc27dfa323496fd144d0b17c906)
and [community model card](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/README.md)
agree on the Q4_K_M identity. The GGUF digest below is the LFS object ID.
Only the small text files were read and checked against their Git blob IDs.
No weight bytes were read, transferred or hashed for this review.

| File at `f63c59bb64da9bc27dfa323496fd144d0b17c906` | Bytes | SHA-256 |
| --- | ---: | --- |
| `Nemotron-Labs-Dory2.0-4B-2.7G-DMix-Q4_K_M.gguf` | 2,687,700,128 | `432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d` |
| `README.md` | 10,035 | `ab28ae1a2eb1d45cbf6ce8a141c100c10e5399debcf8173def6b1c3bb45f6eee` |
| [LICENSE](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/LICENSE) | 2,619 | `2ab44b68365473c112f5092211a38f231cb23e50de68b75a13369adbd76a74df` |
| [NOTICE](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/f63c59bb64da9bc27dfa323496fd144d0b17c906/NOTICE) | 3,433 | `2654d5f9fad7ff6d843145354155fcfe1f2e75d67ec38d7ce6d22e6a690876b6` |

**Reject the same filename on floating main.** The [later template revision](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/2f0659e6a1342bef1c81ba62607ada0951e73746/README.md)
reports unchanged weights, but the [file metadata](https://huggingface.co/api/models/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/tree/2f0659e6a1342bef1c81ba62607ada0951e73746)
is 2,687,700,096 bytes with SHA-256
`768d390dc0b58214a0cfb3ef0fcbb2686c88411f89e6587cf019d6f3654d3cb7`.
The later NOTICE also differs. Keep the approved pin and all sidecars together.

### Rights and provenance

The [NVIDIA BF16 GGUF card](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/a08b6fd522cfca5b2a5d63cb075073da944125c9/README.md)
and community card identify [OpenMDW 1.1](https://raw.githubusercontent.com/OpenMDW/OpenMDW/refs/heads/main/1.1/LICENSE.OpenMDW-1.1).
It grants broad royalty-free use subject to its terms. Distribution of any
covered material requires a copy of the agreement and applicable copyright
and origin notices. Retain the full pinned LICENSE and NOTICE with the file
and include them in any future distribution. A URL alone is insufficient.
Preserve the model card for provenance. The license includes a litigation
termination provision and warranty disclaimers. It places no conditions on
outputs. Review distribution and hosting separately before any public release.

The pinned NOTICE credits NVIDIA for the model and tokenizer. It identifies
170 tensors reused from [Xylolabs' quantization](https://huggingface.co/Xylolabs/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/blob/d4696f51076a1515a1b2edaea03986921a779266/NOTICE)
and preserves Jiyong Youn and Xylolabs attribution. Retain the tensor list
and community provenance. Avoid implying endorsement. The runtime fork
`c7a2009584dce855eb7dece379010e89f1ceb521` has its own code license.

### Acquisition procedure for a later serial slot

1. Metadata-only inventory found no matching name, digest filename or exact
   size in `~/KI-Modelle`, `~/.cache/huggingface` or the two local build-input
   directories. This is a scoped search. Recheck before acquisition, including
   any newly configured model path. Resolve symlinks and group by device and
   inode. Hash an existing candidate only in the approved slot. If verified,
   use it in place. The native CLI can use a symlink named `model.gguf` in
   `build/dory-stage/verified`. Select the same original in the browser.
2. If still absent and ROOT approves acquisition, use one writer and the
   [exact revision and filename](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/resolve/f63c59bb64da9bc27dfa323496fd144d0b17c906/Nemotron-Labs-Dory2.0-4B-2.7G-DMix-Q4_K_M.gguf).
   Keep the sole file and the three pinned sidecars outside the static
   site and Docker mount. Reserve 2,687,716,215 bytes plus filesystem overhead.
   Use an exclusive temporary file in the final directory, a bounded HTTPS
   transfer without credentials, byte progress, cancellation and streaming
   SHA-256. Permit only reviewed Hugging Face storage redirects in this
   acquisition step. Keep signed URLs out of logs. Reject mismatches and
   publish by same-filesystem rename without replacement. Never use a second
   download cache or an intermediate full copy. Stop if the pin is unavailable.
3. Before native execution, verify length and digest as in the
   [native reference procedure](../viewer/dory-native/full/README.md#real-file-gate-and-memory).
   Run one backend at a time. Use **Use file once** for browser trials.
   **Import and load** would create a second physical copy. Skip OPFS import,
   hosted distribution, fallback providers and private prompts. The lab
   has no remote acquisition path. Reapply the same isolated network policy.

## Pending memory and GPU checks

### wasm32 before real weights

The generated CPU glue uses 64-bit seek and stat values and unsigned read
pointers. The heap growth helper caps memory at 4,294,901,760 bytes, one
64 KiB page below 4 GiB. Against the 3,758,096,384-byte bridge budget that
leaves 536,805,376 bytes before runtime costs. Individual tensors are capped
at 512 MiB. The [bridge](../viewer/dory-native/full/bridge.cpp) checks
estimated and actual weights, context and compute. A successful estimate
cannot guarantee fit during transient allocation or growth.

Two pinned wasm32 conversions wrap to zero. The
[4 GiB lazy threshold](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/llama-model-loader.cpp#L1185-L1204)
is bypassed by explicit lazy-off and no mmap. The
[8 GiB quantizer default](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/llama-quant.cpp#L53)
is for quantization workspaces. Inference reads already quantized tensors.
Keep these settings fixed and audit any future lazy or conversion path.

- [ ] In a separate ROOT slot use a synthetic sparse file of the exact
  logical length with deterministic markers around 2³¹ and EOF. Check
  physical usage before selection. Use an isolated probe of the same
  WORKERFS and C stdio path, outside the DMix verifier. Never weaken the
  pinned model check. Verify stat, seek, tell, cross-boundary reads, a
  4 MiB slice boundary, short reads and EOF at 2,687,700,128. Compare exact
  marker bytes. A JS Blob slice alone cannot qualify the C path.
- [ ] Separately grow the same wasm32 configuration in bounded increments
  past 2³¹. Verify low and high pointer writes, fresh heap views after
  growth, a read into an above-boundary buffer, and cancellation and unload.
  Record heap, peak process memory and failure behavior. Use one worker and
  a resource limit. Defer real weights on wrap, stale views, OOM or hangs.
- [ ] After clearance inspect actual tensor types, offsets and sizes with
  checked 64-bit sums. Run native, then each browser via **Use file once**.
  Measure load peaks, effective loop maps, A/B/C/A resets and Stop during
  real load, prefill and decode. Use the fixed 32-token public trials.

### Separate mixed WebGPU work

- [ ] Before compiling the GPU variant, fix the synchronous
  [logits getter](../viewer/dory-native/full/bridge.cpp#L285). It calls
  [llama_get_logits_ith](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/llama-context.cpp#L4655-L4667),
  which can synchronize WebGPU outside the
  [JSPI export list](../viewer/dory-native/full/CMakeLists.txt#L38).
  Prefer copying the 260 tiny logits during the already awaited step and
  exposing a pure accessor. Clear the snapshot on error, reset or unload.
- [ ] Propagate [device loss](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/ggml/src/ggml-webgpu/ggml-webgpu.cpp#L4934-L4949)
  to the active worker and session explicitly. The current callback logs
  loss and the worker suppresses stderr. Invalidate the turn, stop output,
  unload, release locks and require a fresh explicit CPU choice. Test loss
  during initialization, prefill, decode and idle. No silent replay.
- [ ] Check JSPI, shader-f16, actual device buffer, binding, storage,
  workgroup and upload limits. Require WebGPU rejection and synchronized
  CPU completion for every 64-key/32-value GDN pass. Require additional
  synchronized WebGPU math during both prefill and decode before reporting
  **mixed**. Compare tiny logits first and real tokens only after clearance.
  Use the [hardware matrix](dory-browser.md) and
  [viewer interaction plan](dory-browser-integration.md). No visitor GPU
  execution has been demonstrated.
