#!/usr/bin/env bash
# Explicit ROOT serial slot only. One variant at a time, never fetch a toolchain.
set -euo pipefail
cd "$(dirname "$0")/../../.."
dir=$PWD/build/dory-stage/full-cpu
src=$PWD/viewer/dory-native/full
bash "$src/verify-stage.sh"
case "${1:-}" in
  native)
    cd "$dir"
    timeout -k 10s 120s cmake -S . -B out-native -G Ninja -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_C_FLAGS_RELEASE="-O1 -DNDEBUG" -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG"
    timeout -k 15s 30m nice -n 15 prlimit --as=3221225472 -- cmake --build out-native --target dory --parallel 1
    sha256sum out-native/dory
    exit 0 ;;
  cpu) gpu=OFF ;;
  webgpu) gpu=ON ;;
  *) echo 'Choose native, cpu or webgpu' >&2; exit 2 ;;
esac
image=emscripten/emsdk@sha256:33e992367f721747d8008c9141c04fa017139e3557a60e0c80be93a0870fe462
name="dory-full-$1-$$"
timeout -k 15s 60m docker run --rm --name "$name" --pull=never --network=none \
  --cpus=1 --memory=4g --memory-swap=4g --pids-limit=192 --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e EMCC_CORES=1 -e CMAKE_BUILD_PARALLEL_LEVEL=1 -e variant="$1" -e gpu="$gpu" \
  -v "$dir:/src" -w /src --entrypoint /bin/bash "$image" -ec '
    emcc --version
    emcmake cmake -S . -B "out-$variant" -DEMSCRIPTEN_SYSTEM_PROCESSOR=wasm \
      -D CMAKE_BUILD_TYPE=Release -DDORY_GPU="$gpu" -DCMAKE_C_FLAGS_RELEASE="-O2 -DNDEBUG" \
      -DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG"
    cmake --build "out-$variant" --target dory --parallel 1
  ' || { docker stop -t 5 "$name" || true; exit 1; }
node --max-old-space-size=128 "$src/bundle.mjs" "$1"
sha256sum "$dir/site-$1/"*
du -sB1 "$dir"
