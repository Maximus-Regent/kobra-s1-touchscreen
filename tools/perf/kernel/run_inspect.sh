#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'nice -n 19 python -' < /home/z/kobra/scratch/perf/kernel/inspect_kernel.py > /home/z/kobra/scratch/perf/kernel/inspect_dump.txt
echo "Wrote $(wc -l < /home/z/kobra/scratch/perf/kernel/inspect_dump.txt) lines to inspect_dump.txt"
