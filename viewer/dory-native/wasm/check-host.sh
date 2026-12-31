#!/usr/bin/env bash
# No CMake, SDK, browser, model or ggml rebuild.
set -euo pipefail
cd "$(dirname "$0")/../../.."
stage=$PWD/build/dory-stage
port=$stage/wasm-cpu/port
libs=$stage/native/ggml/src
src=viewer/dory-native
cmp "$src/wasm/action.cpp" "$port/cpp/action.cpp"
cmp "$src/gdn.hpp" "$port/cpp/gdn.hpp"
g++ -std=c++17 -Wall -Wextra -Werror -fsyntax-only -I "$port/llama.cpp/ggml/include" "$src/gdn.cpp"
timeout -k 3s 30s nice -n 15 prlimit --as=1073741824 -- \
  g++ -std=c++17 -Wall -Wextra -Werror -O0 -I "$port/cpp" -I "$port/llama.cpp/ggml/include" \
    -DLIBLLAMA_VERSION='"b0-c7a2009"' "$src/wasm/host.cpp" \
    "$libs/libggml-cpu.a" "$libs/libggml-base.a" -lm -pthread -o "$stage/wasm-cpu/host"
viewer/node_modules/.bin/tsc --noEmit --strict --skipLibCheck --target es2022 \
  --moduleResolution bundler --module esnext --lib es2022,dom "$port/src/worker.ts"
node --max-old-space-size=96 "$src/wasm/bundle.mjs" --check
node --max-old-space-size=96 --test --test-concurrency=1 "$src/wasm/check.mjs"
