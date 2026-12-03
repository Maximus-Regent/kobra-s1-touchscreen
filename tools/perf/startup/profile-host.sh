#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
host_python=/home/z/venv-design/bin/python
base=${1:-proto-base}
candidate=${2:-app}
result=${3:-results/host-cold}
mkdir -p "$result"
export KOBRA_PROFILE_STARTUP=1
for run in 1 2 3 4 5; do
    "$host_python" -X importtime host-cold.py "$base" > "$result/base-$run.log" 2> "$result/base-$run.importtime"
    "$host_python" -X importtime host-cold.py "$candidate" --splash > "$result/candidate-$run.log" 2> "$result/candidate-$run.importtime"
done
grep -hE '^(LVGL import|App imports|App constructor|App to first flush)' "$result"/*.log
