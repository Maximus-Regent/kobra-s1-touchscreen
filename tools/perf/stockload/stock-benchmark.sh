#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
bash reboot-preflight.sh --standby
mkdir -p results
exec 9>results/waiter.lock
flock -n 9
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'flock -x /tmp sh -s' <<'SH'
set -e
[ ! -d /tmp/panel.lock ]
[ ! -s /tmp/panel.next ]
mkdir /tmp/panel.lock
printf 'stockload %s\n' "$(date +%s)" > /tmp/panel.lock/owner
SH
ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 kobra 'python -' \
    <stock-benchmark.py >results/stock-benchmark.jsonl 2>results/stock-benchmark.log
PYTHONDONTWRITEBYTECODE=1 python3 stock-frames.py results/stock-benchmark.jsonl
