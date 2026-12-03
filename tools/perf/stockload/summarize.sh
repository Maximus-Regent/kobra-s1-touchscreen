#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
for session in deployed-observation profile camera-recovery services small-services k3 tail; do
    if [ -s "results/$session.jsonl" ]; then
        python3 summarize.py "results/$session.jsonl" > "results/$session.md"
    fi
done
