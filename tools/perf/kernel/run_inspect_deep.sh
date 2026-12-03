#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'nice -n 19 python -' < /home/z/kobra/scratch/perf/kernel/inspect_deep.py > /home/z/kobra/scratch/perf/kernel/inspect_deep.txt
echo "Wrote $(wc -l < /home/z/kobra/scratch/perf/kernel/inspect_deep.txt) lines to inspect_deep.txt"
