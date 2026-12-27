#!/usr/bin/env bash
# Usage: bash viewer/wiki_train/run.sh /path/to/llama-server /path/to/qwen.gguf pages.jsonl NEW_OUTPUT
set -euo pipefail
if (( $# != 4 )); then echo 'Expected llama-server, model, input JSONL, new output path' >&2; exit 64; fi
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4
port=${CC_TRAIN_PORT:-19349}
"$1" -m "$2" --host 127.0.0.1 --port "$port" --embedding --pooling none \
   -t 4 -tb 4 -c 1024 -b 512 -ub 512 -np 1 --no-warmup &
pid=$!
trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
for i in {1..90};do
  kill -0 "$pid"
  if curl -sf --max-time 1 "http://127.0.0.1:$port/health" >/dev/null; then
    kill -0 "$pid"
    python "$(dirname "$0")/pilot.py" "$2" "$3" "$4" --port "$port"
    exit 0
  fi
  sleep 1
done
echo 'Local model did not start' >&2
exit 1
