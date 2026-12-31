#!/usr/bin/env bash
set -euo pipefail
src=$(cd "$(dirname "$0")" && pwd)
cd "$src/../../../build/dory-stage/full-cpu"
for file in bridge.cpp reference.cpp CMakeLists.txt; do cmp "$src/$file" "$file"; done
# Only hash inputs, never a build output or a user-selected file.
digest=$(find ./CMakeLists.txt ./bridge.cpp ./reference.cpp ./tiny.gguf ./dawn-LICENSE \
    ./llama.cpp ./emdawnwebgpu_pkg -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
test "${digest%% *}" = c818a960493c3ac115ae8d32ebe152e12a0299b77676a898e6800837413dca82 ||
    { echo "Staged source mismatch: $digest" >&2; exit 1; }
