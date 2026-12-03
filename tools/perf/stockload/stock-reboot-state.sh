#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra \
    'wget -q -T 3 -O - "http://127.0.0.1:7125/printer/objects/query?print_stats=state&idle_timeout=state&extruder=target&heater_bed=target"; printf "\n"; wget -q -T 3 -O - http://127.0.0.1:7125/server/job_queue/status; printf "\n"; grep MemAvailable /proc/meminfo'
