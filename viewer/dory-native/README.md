# Dory rectangular GDN experiment

Source-only status on Framework, starting at CodeCompass `88ab4d6ab11ec47023df205718a7287ce3948996`.
The headers, input stream, scalar oracle and record reader have been checked. Native linking and the 16-case CPU operator baseline passed independently on Framework (see receipt below). Browser builds, browser placement and model inference remain pending. Nothing here is loaded
by the viewer. Keep R19, Qwen and the [Dory capability gate](../../docs/dory-browser.md) unchanged.

## Inputs and local checks

Framework has x86-64 Linux, GCC/G++ 13.3.0, CMake 3.28.3, Ninja 1.11.1, Make,
Node 24.11.1, Python 3.12.3, Docker 29.4.3 and Compose 5.1.3. The existing viewer
has esbuild 0.25.12, TypeScript 5.9.3 and wllama 4.1.0. No matching Dory CMake
build, Emscripten SDK, Dawn package, patched Binaryen, ccache or wllama builder
image was found in the initial cache checks. No SDK or npm install was run.

GitHub codeload HEAD did not advertise lengths. The pinned Git trees reported
200,971,836 bytes of llama.cpp blobs (28,497,672 under ggml) and 1,539,587 bytes
of wllama blobs excluding its submodule. Measured archives are 40,175,243 and
626,093 bytes respectively. The [Dawn release](https://github.com/google/dawn/releases/tag/v20260317.182325)
package is 127,930 bytes. The local ignored stage occupied 76,009,472 bytes
after verification, including both Git tree inventories. No GGUF is required.

Run Bash blocks from the repository root in order. The first block reuses verified
inputs or fetches bounded public sources on a fresh machine. Stop on any digest
change, even if a Git host repacks an archive. Never use a floating revision.

```bash
set -euo pipefail
root=$PWD
stage=$root/build/dory-stage
pin=c7a2009584dce855eb7dece379010e89f1ceb521
wref=334dd6b449006215d73f6597d35143a486aac088
mkdir -p "$stage/native/src"
(
  cd "$stage"
  fetch_source() {
    if ! test -e "$1"; then
      curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 \
        --max-filesize "$2" --remove-on-error -o "$1" "$3"
    fi
  }
  fetch_source llama.cpp.tar.gz 40175243 "https://codeload.github.com/shan18/llama.cpp/tar.gz/$pin"
  fetch_source wllama.tar.gz 626093 "https://codeload.github.com/ngxson/wllama/tar.gz/$wref"
  fetch_source emdawn.zip 127930 https://github.com/google/dawn/releases/download/v20260317.182325/emdawnwebgpu_pkg-v20260317.182325.zip
  fetch_source dawn-LICENSE 8192 https://raw.githubusercontent.com/google/dawn/18eb229ef5f707c1464cc581252e7603c73a3ef0/LICENSE
  sha256sum --check <<'HASHES'
29e2cb8129150a2fe2f25b2ca88434694994e7cf36000632b4cb757af8abbf87  llama.cpp.tar.gz
7b4a7df86ef89c255aaeb7b7249d6e04fde34e04268a887f66a3e69ec0af4eb7  wllama.tar.gz
8dcae86c630d76b6794b271c6572becba36f4237d132bee121a56638c3d76575  emdawn.zip
e2908f7576fb12be5bdb8480cddb0be62badb498cadb821d043aeaf01b0b0899  dawn-LICENSE
HASHES
  test "$(git get-tar-commit-id < <(gzip -dc llama.cpp.tar.gz))" = "$pin" || exit 1
  test "$(git get-tar-commit-id < <(gzip -dc wllama.tar.gz))" = "$wref" || exit 1
  tar -xzf llama.cpp.tar.gz --no-same-owner -C native/src "llama.cpp-$pin/LICENSE" "llama.cpp-$pin/ggml"
  tar -xzf wllama.tar.gz --no-same-owner "wllama-$wref/"{LICENCE,CMakeLists.txt,cpp,scripts}
  sha256sum --check <<HASHES
94f29bbed6a22c35b992c5c6ebf0e7c92f13b836b90f36f461c9cf2f0f1d010d  native/src/llama.cpp-$pin/LICENSE
5866e3bd7e3cbd3f7c8bea6efd8a1e7fa7cc8de68c30f428aff7c6584a0fb720  wllama-$wref/LICENCE
HASHES
)
```

The two Git archives have MIT top-level licenses. The extracted subsets matched
1,705 and 32 Git blob IDs respectively against the official commit trees. The
Dawn zip matched the release asset digest and its VERSION.txt identifies the
BSD-3-Clause license revision above. Preserve upstream and vendored notices.

```bash
sha256sum --check <<'HASHES'
fd5c7f294f7e91a8cdc95625510f859cb4fbeed7395de37ebb444364b04b120b  viewer/dory-native/CMakeLists.txt
6ae1e7a1ad37ce4a386d1481bc3b9c0a379aedc28773df8af45f538ac07fcb02  viewer/dory-native/gdn.cpp
45c265a2574333502a64376357cf3fb687f639b22730622dfd5bb16a37cb62ab  viewer/dory-native/run.mjs
d9f5793861cbe313c9587abeb0952f777f50faf6e14f77ad6cc8972538b6eca7  viewer/dory-native/check.mjs
b6bdb0cbe16414b88578afcca6e29b29082db2010161b4fe02f427e65557646f  viewer/dory-gdn-fixture.mjs
HASHES
g++ -std=c++17 -Wall -Wextra -Werror -fsyntax-only \
  -I "$stage/native/src/llama.cpp-$pin/ggml/include" viewer/dory-native/gdn.cpp
node --max-old-space-size=64 --test --test-concurrency=1 \
  viewer/check-dory-browser.mjs viewer/check-dory-gdn.mjs viewer/dory-native/check.mjs
du -sB1 "$stage"
```

## Completed 1 — native CPU baseline; reproduction in a ROOT serial slot

Reserve 12 minutes, one build job, 1.5 GiB per compiler process and 25–70 MiB
additional disk including one result. Estimate 1–5 minutes to build, pending
measurement. Keep total incremental storage below 200 MiB. Check the stage
before and after each step and stop if headroom is insufficient. Use a fresh
native binary directory containing only the verified source extraction on first run.
No full llama library, HTTP server, backend registry scan or model load.

```bash
timeout -k 5s 60s cmake -S viewer/dory-native -B "$stage/native" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_FLAGS_RELEASE="-O1 -DNDEBUG" \
  -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
du -sB1 "$stage"
/usr/bin/time -v timeout -k 10s 600s nice -n 15 prlimit --as=1610612736 -- \
  cmake --build "$stage/native" --target dory-gdn --parallel 1
du -sB1 "$stage"
sha256sum "$stage/native/dory-gdn"
timeout -k 5s 45s node --max-old-space-size=64 viewer/dory-native/run.mjs
sha256sum "$stage/native"/gdn-*.bin
du -sB1 "$stage"
```

The runner sends exactly 4,479,296 bytes, SHA-256
`2131598d60cba761a2d57af5f615eea0336a833fa9f4224d2b6135b0c2a40c79`.
Each little-endian record contains five u32 fields (slot, loop, start, tokens,
reset) followed by F32 Q, K, V, scalar gate and beta. See the
[pinned graph](https://github.com/shan18/llama.cpp/blob/c7a2009584dce855eb7dece379010e89f1ceb521/src/models/dory2.cpp#L266-L321)
and [fixture](../dory-gdn-fixture.mjs). There are 64 keys, 32 values, 96 heads,
three updates per token and one sequence. The six native histories each own
196,608 floats. A/B/C correspond to Ananta, Infinity and Luna. The two
synthetic passes represent virtual layers 14 and 38. The operator receives
only slot and loop coordinates. Run two-token prefills for A/B/C, continue A by one token,
reset and prefill A, then continue B/C/A. Each operation runs loops 1 and 2.
These are independent recurrence histories, without transformer loop feedback or KV.

Pass requires 16 ordered CPU completion events and 13,768,960 bytes of results.
For each record verify ten tensor descriptors (F32 tag, four extents, four byte
strides, view offset), all packed updates and the complete next state against
the scalar oracle. Reject nonfinite values or absolute error above
`1e-5 + 1e-4 * abs(reference)`. Compare the compact third updates bit-for-bit
to the strided view. The graph also copies the state with `ggml_cpy` and
verifies it against the packed state before reuse. Only then save
`gdn-<sha256>.bin`. Keep the runner JSON,
stderr, compiler version, binary hash, wall time and peak RSS. The output digest
is deliberately unknown until execution. The child has a 30 s timeout and 16 MiB
output limit. Delete no existing baselines.

## TODO 2 — isolated wllama port, separate expanded ROOT slot

The [4.1.0 build recipe](https://github.com/ngxson/wllama/blob/334dd6b449006215d73f6597d35143a486aac088/scripts/docker-compose.yml)
pins Emscripten 4.0.20 and the Dawn package above. The stock gitlink is
`08c00f2becc85024ef5cb4d705e402bf9a65b0a0`. Use the Dory fork only inside
the ignored port directory. Never replace viewer/node_modules. The
[SDK manifest](https://hub.docker.com/v2/repositories/emscripten/emsdk/tags/4.0.20)
reports 826,599,446 compressed bytes for linux/amd64, already beyond this
stage's cap. Budget 6–10 GiB including the image and intermediates, 4 GiB
container RAM, one CPU, up to 15 minutes for acquisition and 30–90 minutes
per variant after source adaptation. These are planning estimates. No browser
or GPU access is needed for compilation.

```bash
image=emscripten/emsdk@sha256:33e992367f721747d8008c9141c04fa017139e3557a60e0c80be93a0870fe462
timeout -k 10s 15m docker pull --platform=linux/amd64 "$image"
docker image inspect "$image" --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.RepoDigests}}'
port=$stage/wasm
mkdir "$port"
tar -xzf "$stage/wllama.tar.gz" --no-same-owner --strip-components=1 -C "$port"
mkdir -p "$port/llama.cpp"
tar -xzf "$stage/llama.cpp.tar.gz" --no-same-owner --strip-components=1 \
  -C "$port/llama.cpp" "llama.cpp-$pin/"{CMakeLists.txt,LICENSE,cmake,ggml,common,src,include,vendor,tools/mtmd,tools/server}
unzip -q "$stage/emdawn.zip" -d "$port"
test -f "$port/emdawnwebgpu_pkg/emdawnwebgpu.port.py"
```

Port prerequisites, still open before trying the build below.

1. Replace both Git probes in the staged CMakeLists.txt and the submodule check
   and Git probes in scripts/build_worker.sh with verified archive metadata.
   Set build number 0 (archive sentinel) and commit c7a2009 in both. Require
   `b0-c7a2009` in worker and packed WASM. Retain the runtime version checks.
   Review the common/server/mtmd API, linker wrappers and RPC transport against
   the new revision. Record and hash the exact patch before building.
2. Factor the graph and slot logic in gdn.cpp out of stdio. Add a test-only
   bounded binary action through cpp/glue.hpp, wllama_action and the worker.
   Accept only the fixed fixture before model initialization, one frame at a
   time, in order. Transfer raw bytes, return descriptors, packed and selected
   F32 plus execution events. Keep the six histories in one worker. On timeout,
   invalid input, abort or unload terminate it and discard every history.
   Keep zero RPC workers and one compute thread. Never send expected values.
3. For the WebGPU variant, allocate the graph through the backend scheduler,
   require rejection of the rectangular op by WebGPU, then capture the
   scheduled backend for each node and completion after synchronization.
   Preserve CPU fallback. A support query alone cannot establish execution.
   Keep the model path gated separately until slot routing (`task.id_slot`),
   the empty override sentinel, loop controls and real KV isolation are tested.
4. Force a same-origin local packed WASM path. Disable the generated CDN
   defaults, remote model loading and network fallback in this test bundle.
   Skip compat, patched Binaryen, Compose's package installation and automatic
   parallelism. Use the existing esbuild CLI. No tsup installation is needed for
   this proposed standalone test bundle.

Proposed commands after those changes, first with `variant=cpu`. Only after
CPU acceptance repeat with `variant=webgpu` in its own output directory.
Use a free container name and stop that container on timeout. No GPU passthrough.

```bash
variant=cpu
(
  cd "$port"
  node cpp/generate_glue_prototype.js
  bash scripts/build_worker.sh
  grep -F "LIBLLAMA_VERSION = 'b0-c7a2009'" src/workers-code/generated.ts
)
name="dory-build-$variant-$$"
timeout -k 15s 90m docker run --rm --name "$name" --pull=never --network=none \
  --cpus=1 --memory=4g --memory-swap=4g --pids-limit=192 \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e EMCC_CORES=1 -e CMAKE_BUILD_PARALLEL_LEVEL=1 \
  -e variant="$variant" -v "$port:/src" -w /src --entrypoint /bin/bash "$image" -ec '
    emcc --version
    cmake --version
    gpu=OFF
    if test "$variant" = webgpu; then gpu=ON; fi
    emcmake cmake -S . -B "out-$variant" -DEMSCRIPTEN_SYSTEM_PROCESSOR=wasm \
      -DLLAMA_BUILD_NUMBER=0 -DLLAMA_BUILD_COMMIT=c7a2009 -DLLAMA_WASM_MEM64=OFF \
      -DGGML_RPC=ON -DGGML_WEBGPU="$gpu" -DGGML_WEBGPU_JSPI=ON \
      -DEMDAWNWEBGPU_DIR=/src/emdawnwebgpu_pkg -DGGML_OPENMP=OFF -DGGML_CCACHE=OFF \
      -DLLAMA_OPENSSL=OFF -DWLLAMA_TEST_BACKEND=OFF -DWLLAMA_COMPAT=OFF
    cmake --build "out-$variant" --target wllama --parallel 1
  ' || { docker stop -t 5 "$name" || true; exit 1; }
(
  cd "$port"
  node scripts/pack_wasm.js "out-$variant/wllama.wasm" src/wasm/wllama.wasm
  node scripts/check_wasm_version.js
  mkdir "capture-$variant"
  cp src/wasm/wllama.wasm "capture-$variant/"
  "$root/viewer/node_modules/.bin/esbuild" src/index.ts --bundle --platform=browser \
    --format=esm --outfile="capture-$variant/wllama.js"
  sha256sum "capture-$variant/"*
  du -sB1 .
)
```

## TODO 3 — browser acceptance, separately scheduled

Run through an isolated viewer test entry using the real worker and packed module.
Check secure context, cross-origin isolation, shared memory, WASM relaxed SIMD,
threads and exceptions. Require JSPI for WebGPU. Test Firefox's CPU-only path
separately where JSPI is absent. Record unsupported configurations. Compare
each CPU and GPU-requested capture against both the saved native data and the
scalar oracle with identical inputs and tolerances. Require the exact reset,
continuation, layout and completion checks above. Exercise cancellation and a
fresh restart. Confirm no outbound data or cloud route.

[Rectangular GDN support](https://github.com/ggml-org/llama.cpp/pull/32765) is
limited to CPU, CUDA and Metal in the pinned design. Record CPU if all math runs
on CPU. Only report mixed if distinct GPU math also finishes. A WebGPU adapter,
copies or a CPU fallback alone cannot demonstrate GPU math. Record missing
devices and device loss separately. Use the [hardware matrix](../../docs/dory-browser.md)
for Chrome and Firefox on Radeon 780M, RTX and Android/Fairphone. All are pending.
This operator test cannot qualify Q4_K_M weights, memory fit or Dory inference.

## Independent Framework CPU receipt (31 December 2026)

The bounded build completed in 29.05 seconds wall time using one build job; maximum compiler RSS was 328,440 KiB. All 16 real CPU GDN operations completed and matched the independent JavaScript oracle, including six role/loop histories, reset, full state and selected strided output. The 17 synthetic Node tests also passed.

- Input SHA-256: `2131598d60cba761a2d57af5f615eea0336a833fa9f4224d2b6135b0c2a40c79`
- Native binary SHA-256: `0bedd2b38c27a4391d34286ddd2eae55e1b4b71cdbaf45550b8e3b4ac5c12e35`
- Output 13,768,960 bytes SHA-256: `9d50737fbd273cb59134875678042f09dccbf9c1581f3014dc5c484d70032633`

No model was loaded, no GPU/browser was used, and this result establishes only the native rectangular operator baseline. Generated binaries and inputs are deliberately not committed.
