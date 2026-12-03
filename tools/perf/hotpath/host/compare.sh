#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
label=$1
app=$2
mkdir -p results
for mode in cpu alloc timing memory; do
    bash run.sh "$app" "$mode" --repeats 3 >"results/$label-$mode.log" 2>&1
done
bash run.sh "$app" timing --repeats 3 --interval .001 >"results/$label-timing-1ms.log" 2>&1
