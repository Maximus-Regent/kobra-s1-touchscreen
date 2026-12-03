#!/usr/bin/env bash
set -euo pipefail
owner=$(ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'cat /tmp/panel.lock/owner 2>/dev/null || true')
[[ $owner == design\ * ]]
for cmdline in /proc/[0-9]*/cmdline; do
    args=()
    mapfile -d '' args 2>/dev/null < "$cmdline" || continue
    if [[ ${args[1]-} == /home/z/kobra/scratch/perf/pipeline/test-panel.sh && ${args[2]-} == guarded ]]; then
        pid=${cmdline#/proc/}
        kill -TERM "${pid%/cmdline}"
        exit 0
    fi
done
exit 1
