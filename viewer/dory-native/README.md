# Dory rectangular GDN experiment

The native baseline and the new host-side wllama action both passed all 16 cases
on Framework. The isolated operator also passed in two browsers. Full-model inference remains
pending. The CPU port starts at CodeCompass `7a309b46a0f9769d53d209a9156310de4acab00a`.
The viewer never imports this experiment. Keep R19, Qwen and the
[Dory capability gate](../../docs/dory-browser.md) unchanged.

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
94bb12a1995d334c6c3d7c92f8f2c423f29d69b2def3ccb3b08a65c0a71ef832  viewer/dory-native/gdn.cpp
ad439d64cfc9b1da5169eb8e10d24c67ac75c59705a2c673045e6511019f0652  viewer/dory-native/gdn.hpp
76b6a4cd2fa7b00571f73bd295c17d6491aafd4724d1d8477fc83c085a7ab484  viewer/dory-native/run.mjs
19589b91320f874264c01b6f7d204b93dc45a68619f98556c66039b94c9e401d  viewer/dory-native/wire.mjs
d9f5793861cbe313c9587abeb0952f777f50faf6e14f77ad6cc8972538b6eca7  viewer/dory-native/check.mjs
b6bdb0cbe16414b88578afcca6e29b29082db2010161b4fe02f427e65557646f  viewer/dory-gdn-fixture.mjs
HASHES
g++ -std=c++17 -Wall -Wextra -Werror -fsyntax-only \
  -I "$stage/native/src/llama.cpp-$pin/ggml/include" viewer/dory-native/gdn.cpp
node --max-old-space-size=64 --test --test-concurrency=1 \
  viewer/check-dory-browser.mjs viewer/check-dory-gdn.mjs viewer/dory-native/check.mjs
du -sB1 "$stage"
```

## 1. Native CPU baseline completed on Framework

Reserve 12 minutes, one build job, 1.5 GiB per compiler process and 25–70 MiB
additional disk including one result. The original build took 29.05 seconds. Keep total incremental storage below 200 MiB. Check the stage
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
stderr, compiler version, binary hash, wall time and peak RSS. The original
binary hash below predates the shared-header refactor. Compare the output,
which can also vary slightly with compiler and architecture. The child has a 30 s timeout and 16 MiB
output limit. Delete no existing baselines.

## 2. Staged CPU action and host checks

[prepare.mjs](wasm/prepare.mjs) verifies both source archives before extracting
only ggml, licenses and the required wllama 4.1.0 files. The staged
[CMake target](wasm/CMakeLists.txt) replaces the full llama/server target.
Both it and the patched worker generator use archive revision `b0-c7a2009`.
Zero is a build-number sentinel. The stock gitlink
`08c00f2becc85024ef5cb4d705e402bf9a65b0a0` stays out of this build.
The staged changes retain the real wllama proxy, GLUE generator and codec,
worker queue, JSPI calls, WASM packer and version check. They omit the model
loader, file service, RPC transport, WebGPU patch and CDN generation.

The [action](wasm/action.cpp) accepts only `dory_gdn` in a fresh session.
GLUE v1 wraps a single raw input (`dgdn_req`, 186,668 or 373,292 bytes
including the envelope). Check the tag, size, fixed schedule and coordinates
before the upstream reader copies the payload. Every `dgdn_res` contains an
observed completion string and one raw native-format record. C++ owns all
six histories and enforces 16 calls. Both targets use [the same graph](gdn.hpp)
and [wire checks](wire.mjs). No oracle or native values enter the worker.

Run from the root after the native baseline is available. The port directory
already exists on Framework. Preparation refuses to overwrite an existing port.
The tree hash covers the initial source stage before CMake or packing. If changing
sources, preserve the previous port separately and regenerate from the archives.

```bash
set -euo pipefail
stage=$PWD/build/dory-stage
port=$stage/wasm-cpu/port
if ! test -d "$port"; then
  node --max-old-space-size=96 viewer/dory-native/wasm/prepare.mjs
fi
tree_hash=$(cd "$port" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
test "${tree_hash%% *}" = b8c24ad5e7565ddae186a033233e2f3091c57b3b45d82341f0499e6cbe74ffc1
bash viewer/dory-native/wasm/check-host.sh
du -sB1 "$stage"
```

The check compiles one small host translation unit against the existing native
static libraries. It syntax-checks the shared CLI, type-checks the staged worker
and bundles the page in memory. Node replays the host replies through the real
proxy and worker JS with simulated transport, heap and Emscripten startup.
All 16 host records matched the independent native capture byte-for-byte, SHA-256
`9d50737fbd273cb59134875678042f09dccbf9c1581f3014dc5c484d70032633`.
Other checks cover invalid frames, ordering, version, cancellation and unload.
These checks do not exercise WASM or a browser.

## 3. Completed CPU WASM build · reproduce only in a ROOT slot

Use the [4.1.0 SDK version](https://github.com/ngxson/wllama/blob/334dd6b449006215d73f6597d35143a486aac088/scripts/build_wasm.sh)
and the [linux/amd64 image](https://hub.docker.com/v2/repositories/emscripten/emsdk/tags/4.0.20)
pinned below. The 826,599,446-byte compressed pull needs an expanded slot.
Plan 6 GiB free including the image and scratch, 4 GiB container RAM, one CPU,
up to 15 minutes for acquisition and a 30-minute build ceiling. Estimate 2–10
minutes for the ggml-only compile. These are unmeasured estimates. No Dawn,
patched Binaryen, package install, GPU access or weights are needed. Keep the
port's CMake output and all page artifacts inside the ignored stage.

```bash
image=emscripten/emsdk@sha256:33e992367f721747d8008c9141c04fa017139e3557a60e0c80be93a0870fe462
timeout -k 10s 15m docker pull --platform=linux/amd64 "$image"
docker image inspect "$image" --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.RepoDigests}}'
name="dory-cpu-$$"
timeout -k 15s 30m docker run --rm --name "$name" --pull=never --network=none \
  --cpus=1 --memory=4g --memory-swap=4g --pids-limit=192 \
  --user "$(id -u):$(id -g)" -e HOME=/tmp -e EMCC_CORES=1 -e CMAKE_BUILD_PARALLEL_LEVEL=1 \
  -v "$port:/src" -w /src --entrypoint /bin/bash "$image" -ec '
    emcc --version
    cmake --version
    emcmake cmake -S . -B out -DEMSCRIPTEN_SYSTEM_PROCESSOR=wasm -DCMAKE_BUILD_TYPE=Release
    cmake --build out --target wllama --parallel 1
  ' || { docker stop -t 5 "$name" || true; exit 1; }
node --max-old-space-size=128 viewer/dory-native/wasm/bundle.mjs
sha256sum "$stage/wasm-cpu/site/"*
du -sB1 "$stage"
```

The packer must match the generated worker version. The page embeds the size
and SHA-256 of that local packed module, checks both before compilation, and
requires `b0-c7a2009` plus `dgdn-v1` from the worker before dispatch.
The WASM heap starts at 64 MiB with a 128 MiB ceiling. There is one compute
thread, no pthread pool and no remote source option.

## 4. Completed CPU browser operator · separate GPU slot pending

After ROOT schedules browser access, run
`node viewer/dory-native/wasm/serve.mjs` and open
[the isolated test page](http://127.0.0.1:17431/). This optional static server
allows only four local assets and supplies COOP, COEP and CSP. No inference
server is involved. Click **Run CPU test**, abort mid-run, then start a fresh
run and save the complete JSON receipt. Check the network log for local assets
only. The page accepts no paths, prompts or user files. Abort, page exit,
failure, completion and the 60-second timeout unload the worker. Compilation
already in progress can settle after abort, but cannot start a worker.
The page compares every record with the scalar reference and digest-checked
native capture. A different browser result hash is acceptable only within the
per-element tolerances. The SHA identifies the capture, not operator placement.

Check secure context, cross-origin isolation, shared memory, WASM SIMD,
threads and exceptions. Require JSPI for WebGPU. Test Firefox's CPU-only path
separately where JSPI is absent. Record unsupported configurations. The GPU-requested
variant is separate future work. It needs the ggml scheduler, operator-level
backend rejection and synchronized completion traces, then the same comparison
and abort tests. Before any model trial, also resolve real server slot selection,
the override sentinel, loop controls and real KV isolation per the capability gate.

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

## Independent browser operator receipt

ROOT11848 used Emscripten 4.0.20, linux/amd64, with the pinned image above.
The packed module measured **773,055 bytes**, SHA-256
`164176c68594d3bac1cac77f9314f091067ee078d0b72d3fd13226d0f20512f1`.
ROOT46324 reported the following outcomes after aborting mid-run and starting fresh.

| Browser | Secure / isolated / shared memory / JSPI | CPU GATED_DELTA_NET | Capture |
| --- | --- | --- | --- |
| Chromium 151.0.7922.34 | yes / yes / yes / yes | 16/16 | 13,768,960 bytes |
| Firefox 153 | yes / yes / yes / yes | 16/16 | 13,768,960 bytes |

Both browser outputs had SHA-256
`1a26481f97b2c0aa07241bb183aa55f83d3bafc392c8f6af461793db4676f5a0`.
Both passed the scalar and native comparisons within tolerance. The native
capture has a different byte digest. ROOT reported four local assets only,
no external requests, no page errors and worker unload. The packed module
and native capture hashes were rechecked locally. These runs cover the
weight-free CPU operator. [Full model work](full/README.md) has its own gate.
