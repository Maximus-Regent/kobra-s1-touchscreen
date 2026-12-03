#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    date
    printf "Panel lock\n"
    cat /tmp/panel.lock/owner 2>/dev/null || :
    printf "CMA counters\n"
    grep -i cma /proc/meminfo || :
    printf "Relevant processes\n"
    ps | grep -E "K3SysUi|mjpg_streamer|python main.py" | grep -v grep || :
    p=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) && readlink "/proc/$p/cwd" || :
    printf "Rockchip heap bitmap\n"
    if [ -r /proc/rk_dma_heap/alloc_bitmap ]; then
        cat /proc/rk_dma_heap/alloc_bitmap
    else
        printf "Not exposed\n"
    fi
' | tee -a evidence/cma.log
