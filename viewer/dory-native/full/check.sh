#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../../.."
stage=$PWD/build/dory-stage
dir=$stage/full-cpu
src=$PWD/viewer/dory-native/full
bash "$src/verify-stage.sh"
for file in "$src"/*.mjs; do node --check "$file"; done
(
  cd "$dir"
  flags=(-std=c++17 -Wall -Wextra -Werror -I llama.cpp/include -I llama.cpp/src -I llama.cpp/ggml/include -I llama.cpp/vendor)
  timeout 30s g++ "${flags[@]}" -fsyntax-only bridge.cpp reference.cpp
  timeout 30s g++ "${flags[@]}" -DDORY_GPU -fsyntax-only bridge.cpp
  timeout 20s g++ -std=c++17 -I llama.cpp/include -I llama.cpp/src -I llama.cpp/ggml/include -I llama.cpp/ggml/src -I llama.cpp/vendor -fsyntax-only llama.cpp/src/models/dory2.cpp llama.cpp/ggml/src/ggml-backend.cpp
  timeout 20s g++ "${flags[@]}" "$src/check-gguf.cpp" "$stage/native/ggml/src/libggml-base.a" -pthread -lm -o check-gguf
  ./check-gguf
)
node --max-old-space-size=96 "$src/bundle.mjs" check
node --max-old-space-size=96 --test --test-concurrency=1 "$src/check.mjs"
