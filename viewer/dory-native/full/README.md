# Dory full graph laboratory

**Isolated experiment.** The production provider remains closed. The
[weight-free operator](../README.md#independent-browser-operator-receipt)
and the full graph have separate gates. Earlier native and Chromium WASM CPU
runs matched the fixed DMix A/B/C/A greedy tokens. Firefox loaded the model
but exceeded the first turn deadline. A diagnostic recorded 13 of 34
synchronized CPU GDN completions before timeout. Those intervals include
preceding graph work. The lifecycle check below does not establish Firefox
inference parity, language quality or GPU execution.

## Source and reproducibility

Use the existing pinned [inputs and licenses](../README.md#inputs-and-local-checks)
in `build/dory-stage`, the existing native ggml-base archive and the viewer's
installed esbuild and noble hashes. No install, pull, wllama rebuild or new
checkout is needed on Framework. The isolated executable calls the
[exact Dory fork](https://github.com/shan18/llama.cpp/tree/c7a2009584dce855eb7dece379010e89f1ceb521)
directly. Its internal context, graph and scheduler APIs are revision-specific.
The stock viewer gitlink lacks this architecture. The frozen wllama probe,
stock Qwen worker and production bundle stay separate.

Run from repository root with Node 24 and Bash. Framework already has the
prepared directory. On fresh inputs only, preparation refuses an existing path.

```bash
lab=viewer/dory-native/full
dir=$PWD/build/dory-stage/full-cpu
if ! test -e "$dir"; then node --max-old-space-size=96 "$lab/prepare.mjs"; fi
bash "$lab/check.sh"
```

Preparation verifies llama.cpp and Dawn archive digests and creates only the
isolated tree. Two local edits name the packed GDN result by virtual layer for
observation and cap CPU buffer groups at 512 MiB for wasm32. The rectangular
backend exclusion remains intact. `verify-stage.sh` checks the copied sources
and the sorted SHA-256 manifest of all inputs before checks and each build.
Its digest is `c818a960493c3ac115ae8d32ebe152e12a0299b77676a898e6800837413dca82`.
Generated inputs plus the tiny host checker occupy 47,902,720 bytes on Framework.

`check.sh` syntax-checks both bridge configurations, the native CLI and both
edited upstream translation units, links only a small GGUF reader to the
existing ggml-base, checks JS bundles in memory and runs Node tests. The
reader accepted all 55 tensors and validated their row data. The page test
uses a simulated DOM, worker and locks. Neither check executes a model.

## Serial slots for ROOT

Start with native tiny inference. Stop on any error or unexpected allocation.
One build at a time. The following commands are pending approval.

```bash
set -euo pipefail
lab=viewer/dory-native/full
dir=$PWD/build/dory-stage/full-cpu
bash "$lab/build.sh" native
for loops in 2 1 3 4; do
  (cd "$dir" && timeout -k 5s 90s nice -n 15 prlimit --as=1073741824 -- \
    ./out-native/dory tiny "$loops" > "ref-$loops.jsonl")
  test "$(wc -l < "$dir/ref-$loops.jsonl")" = 8
  sha256sum "$dir/ref-$loops.jsonl"
done
```

Then schedule CPU WASM compilation and the browser separately.

```bash
bash viewer/dory-native/full/build.sh cpu
# In the browser slot only
node viewer/dory-native/full/serve.mjs cpu
```

| Target | Limits | Planning estimate, unmeasured |
| --- | --- | --- |
| Native Release O1 | 1 job, 120 s configure, 30 min build, 3 GiB per build process | 5–20 min, reserve 2 GiB disk |
| CPU WASM Release O2 | 1 CPU, 1 job, 4 GiB RAM, no additional swap, 192 PIDs, 60 min | 10–45 min, reserve 2 GiB disk |
| Later WebGPU build | same WASM limits, separate output | 10–45 min, reserve 2 GiB disk |

Both containers reuse linux/amd64 Emscripten 4.0.20
`emscripten/emsdk@sha256:33e992367f721747d8008c9141c04fa017139e3557a60e0c80be93a0870fe462`
with pulls and networking disabled. Only the isolated tree is mounted. Keep
any real file outside that tree. Capture wall time, peak RSS, build logs,
printed binary/site hashes and disk totals. Each packer creates a fresh site,
rejects WASM larger than 64 MiB and pins its exact size and digest in the
worker. Keep earlier site receipts before rebuilding.

## Tiny acceptance before DMix

Open `http://127.0.0.1:17432/` in an isolated top-level tab. This loopback
fixture serves exactly six static assets. All inference is in the dedicated
worker. Click **Test tiny graph** at two loops, then repeat at 1, 3 and 4.
Save the full text of `#trace` as a JSON array under the ignored stage for
each run. Compare one capture at a time, for example at two loops.

```bash
dir=$PWD/build/dory-stage/full-cpu
node viewer/dory-native/full/compare-tiny.mjs "$dir/ref-2.jsonl" 2 < "$dir/browser-2.json"
```

The generated GGUF v3 is 470,848 bytes, SHA-256
`739ded305da23de74aec08f3469045df1603bbbd52691fc28092058dee9b074c`.
It has 260 synthetic vocabulary entries, a repeated GDP and attention pair,
an output FFN and a Q4_K down projection. It retains 64-key/32-value heads,
three updates and kernel width four. It has no language quality target.
Defaults of one loop and per-loop attention exercise the loader overrides.
The bridge validates the effective layer map, last-loop attention and separate
GDP and convolution history on every virtual pass. It requires each expected
rectangular GDN exactly once per forward call.

One model and context serve sequence IDs 0/1/2 for Ananta, Infinity and Luna.
Each has 1,024 positions with explicit batch positions, separate KV and no
context shift. The bridge checks every slot's position after processing and
erasure. The fixture runs clean prefill and one teacher-forced continuation
per role, then interleaves roles and resets A while B and C have live state.
Check all 260 logits at every step with absolute tolerance
`1e-5 + 1e-4 * abs(reference)` and exact greedy tokens. Native A/B/C/A includes
a second clean A. Reject missing rows, nonfinite results or divergent tokens.

Repeat in Chromium and Firefox. Race two tabs, Stop during verification,
prefill and decode, close the owner, retry explicitly and check stale output,
worker release, quota denial, corrupt cache, offline reuse and deletion. Check
the six-asset allowlist and zero outbound requests. The page and worker each
hold a distinct exclusive Web Lock. A follower fails immediately. Stop
terminates the worker, discards late events and waits up to two seconds to
reacquire the resident lock. Load and turn deadlines are 600 and 120 seconds.
No automatic takeover, replay, Qwen, hosted or server fallback. Exclusion is
per origin and storage partition. The two public hosts remain separate.

## Firefox lifecycle receipt

The [page](page.mjs) binds callbacks to the originating session, terminates
the worker once and rejects messages at or beyond 120,000 ms from Ask even
if timer delivery is late. Progress cannot extend the turn. Restart requires
an explicit action after cleanup.

Firefox 153 ran the lab HTML and CPU page with an inert worker in two tabs.
The cache button started the fixture without reading a cache or model.
The second tab was refused while the owner held both Web Locks. Stop,
pagehide, ordinary history reload, explicit restart, timeout at 120,000.84 ms
and explicit takeover passed. Four workers opened and closed, with one active
at most. The history return did not exercise a persisted back/forward cache
restore. The run recorded zero errors, zero IPv4/IPv6 firewall drops, no OOM
and a 759,050,240-byte group peak under the 5 GiB limit.

The loopback server returned three HTML, three page, seven policy, four
worker and one navigation responses. This five-path inert fixture is separate
from the six-asset graph gate above. Keep both gates.

| SHA-256 | Value |
| --- | --- |
| Page source | `478cd2a1a4673989f061c86045dd4f14525c716d087c70231407ca7b144dafdf` |
| Lifecycle tests, 20/20 | `615906de3fd7ac622d4c351cc894b0cdc86183817c15f6de593e0bf162b2a5a1` |
| Acceptance kit, 8/8 offline | `d44087ba7dd0460588c78122a7d0078db897c36c43d3a2f7d98a93cf1d7e3ed5` |
| Firefox receipt | `d458e8703bbfd4ee3c9b091015f04774bdecdf3217e1dcb2c87d8160d4920575` |

## Real file gate and memory

Only after a distinct model slot and license/NOTICE review, the fixed acquisition
pin is [DMix Q4_K_M at f63c59b](https://huggingface.co/Me-Daniel/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF/resolve/f63c59bb64da9bc27dfa323496fd144d0b17c906/Nemotron-Labs-Dory2.0-4B-2.7G-DMix-Q4_K_M.gguf).
The lab has no model URL input or downloader. Use **Use file once** for
read-only testing. **Import and load** explicitly writes a verified OPFS
copy. **Load verified cache / take over** rechecks the digest. Every start
runs tiny first and frees it before opening DMix. File-only and cached reads
use the same 2,687,700,128-byte identity and SHA-256 below. OPFS publishes on
successful close only. A partial placeholder cannot pass verification. Delete
it explicitly under the same locks. Allow 2,691,894,432 free quota bytes for
an import in addition to existing usage. A file and one cache copy together
take 5,375,400,256 bytes before filesystem overhead.

Native reference after approval only, with the single acquired file named
`build/dory-stage/verified/model.gguf` outside the Docker mount and static site.
The native CLI trusts its caller. Check before each invocation.

```bash
set -euo pipefail
(
  cd build/dory-stage/verified
  test "$(stat -Lc %s model.gguf)" = 2687700128
  echo '432afbb6dfd9d6c0acbed345fbf01eff3c75c5afaf5d35c8573a63a840cbdb4d  model.gguf' | sha256sum -c -
  timeout -k 10s 10m nice -n 15 prlimit --as=5368709120 -- \
    ../full-cpu/out-native/dory verified 2 > native-2.jsonl
)
```

- The WASM heap starts at 128 MiB with a 5 MiB stack and 4,294,967,296-byte
  maximum. No memory64, mmap, repacking, lazy loading or pthread pool.
  A read-only WORKERFS mount and SHA-256 each process at most 4 MiB per
  slice. Test actual seeks across 2 GiB and growth past the signed boundary.
- The bridge first uses `no_alloc`, releases that graph, then checks the
  actual allocation report too. Weights + context + compute must fit
  3,758,096,384 bytes with a 536,870,912-byte reserve. If weights occupied
  exactly the file length, 1,070,396,256 bytes would remain inside the budget.
  Reject individual tensors over 512 MiB. Record both reports and heap size
  before asking. These estimates cannot guarantee fit, fragmentation,
  transient copies, process RSS, upload staging or device memory.
- One compute thread, batch and microbatch 128, F16 KV and no rollback.
  Logical attention bytes per distinct cache layer are
  `3 * 1024 * 2 * (K_gqa + V_gqa)`. F32 state per virtual GDP layer is
  `3 * 4 * (sk * inner + (kernel - 1) * (3 * inner + 4 * hk * sk))`.
  Tiny has 393,216 attention bytes and 65,280 recurrent bytes per pass.
  At sk 64, inner 3,072, hk 8 and kernel 4 the latter becomes 2,764,800 bytes
  per virtual GDP layer. Confirm the real metadata, layer counts, padding
  and allocation reports before relying on totals.

Use **Ask** with each fixed public role A/B/C/A. Compare ChatML token IDs,
greedy outputs and EOS with native at identical loops, 128 input tokens
maximum, 32 output tokens maximum, no adapters. Record the trace before
another turn. Repeat after cancellation and explicit reload. No private input.

## Mixed execution remains a separate experiment

After CPU acceptance and separate ROOT clearance, use `bash viewer/dory-native/full/build.sh webgpu`
and later `node viewer/dory-native/full/serve.mjs webgpu` with the CPU server
stopped. Require JSPI, the staged Dawn package, an actual WebGPU device and
the tiny pass first. Check adapter storage binding, buffer, workgroup and
allocation limits before any DMix attempt. Record device loss and errors.

The scheduler callback samples backend assignments after split synchronization.
Rectangular GDN must reject WebGPU and complete on CPU. A mixed result also
requires completed WebGPU MUL_MAT, SSM_CONV or FLASH_ATTN_EXT in both prefill
and decode. An adapter, transfer or layer request alone cannot pass. Loop
zero denotes fixed GDP outside the repeated block. Compare saved real
`#trace` result objects as `cpu` and `gpu` in
`node viewer/compare-dory.mjs < pair.json`. Follow the
[hardware matrix](../../../docs/dory-browser.md) and
[viewer acceptance plan](../../../docs/dory-browser-integration.md) before
any live integration. No hardware, speed or model support claim is implied.
