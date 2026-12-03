#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
case "${1:-}" in observe|restore) ;; *) exit 2 ;; esac
python3 stock-source.py stock-live.py |
    ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 kobra "python - $1" \
    >"results/stock-live-$1.jsonl" 2>"results/stock-live-$1.log"
python3 stock-frames.py "results/stock-live-$1.jsonl"
