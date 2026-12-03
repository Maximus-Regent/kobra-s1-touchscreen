#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export KOBRA_MEMORY_HOST=127.0.0.87
run() {
    label=$1
    shift
    KOBRA_MEMORY_OUTPUT="$PWD/results/$label.jsonl" bash run-host.sh "$PWD/prototype-base" \
        --seconds 25 --sample 3 "$@"
}
run followup-control-a
run cache2048 --image-cache 2097152
run cache0 --image-cache 0
run subset-icons --subset "$PWD/subset"
PYTHONOPTIMIZE=1 run optimize1
KOBRA_PYTHON_FLAGS='-X frozen_modules=off' run frozen-off
KOBRA_PYTHON_FLAGS='-X frozen_modules=on' run frozen-on
run followup-control-b
run trace --trace
