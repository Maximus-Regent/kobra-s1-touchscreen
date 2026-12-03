#!/bin/bash
set -uo pipefail
cd /home/z/kobra
root=$PWD/scratch/ux-fix2
phase=$1
app=$2
export PYTHONDONTWRITEBYTECODE=1
shift 2
pids=()
for j in "$@"; do
    round=2
    tag=$j
    if [[ $j == r1-* ]]; then round=1; j=${j#r1-}; fi
    work=/tmp/kobra-ux2-walk-$phase-$tag
    out=$root/shots/$phase/$tag
    mkdir -p "$work/gcodes" "$out"
    cp /home/z/design-host/r5/gcodes/*.png "$work/gcodes/"
    WALK_WORK="$work" KOBRA_HERO_DISPLAY_LIB="$PWD/scratch/integ/evidence/art-r41/libhero_display-host.so" \
        timeout 450 /home/z/venv-design/bin/python -B "scratch/review/fable-walk$round/harness/walk.py" \
        "$j" "$out" "$app" >"$root/logs/walk-$phase-$tag.log" 2>&1 &
    pids+=("$!")
done
for j in "$@"; do
    wait "${pids[0]}"
    printf '%s %s\n' "$?" "$j"
    pids=("${pids[@]:1}")
done
