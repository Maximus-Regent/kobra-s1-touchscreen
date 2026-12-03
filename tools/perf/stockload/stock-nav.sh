#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
bash reboot-preflight.sh --standby
[[ ${1:-} =~ ^[a-z0-9-]+$ ]]
plan=$(python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1])),separators=(",",":")))' "$1.json")
[[ "$plan" != *"'"* ]]
{
    python3 stock-source.py stock-live.py
    cat stock-nav.py
} | ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 kobra \
    "STOCK_NAV_PLAN='$plan' python - nav" >"results/$1.jsonl" 2>"results/$1.log"
python3 stock-frames.py "results/$1.jsonl"
