#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export KOBRA_MEMORY_HOST=127.0.0.83
app=$PWD/${1:-prototype-base}
run() {
    label=$1
    shift
    KOBRA_MEMORY_OUTPUT="$PWD/results/$label.jsonl" bash run-host.sh "$app" --seconds 25 --sample 3 "$@"
}
run control-a
MALLOC_ARENA_MAX=1 run arena1
MALLOC_ARENA_MAX=2 run arena2
run trim --trim
run control-b
run glyph128 --glyphs 128
run glyph512 --glyphs 512
run mmap-fonts --mmap-fonts
run subset-icons --subset "$PWD/subset"
run control-c
run cache512 --image-cache 524288
run cache2048 --image-cache 2097152
PYTHONOPTIMIZE=1 run optimize1
KOBRA_PYTHON_FLAGS='-X frozen_modules=off' run frozen-off
KOBRA_PYTHON_FLAGS='-X frozen_modules=on' run frozen-on
run control-d
run trace --trace
