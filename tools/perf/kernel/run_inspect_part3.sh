#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'nice -n 10 python -u -' < /home/z/kobra/scratch/perf/kernel/inspect_part3.py > /home/z/kobra/scratch/perf/kernel/inspect_part3.txt 2>&1
echo "Wrote $(wc -l < /home/z/kobra/scratch/perf/kernel/inspect_part3.txt) lines"
