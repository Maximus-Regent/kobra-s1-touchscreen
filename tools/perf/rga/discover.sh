#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra '
    uname -a
    id
    head -n 1 /proc/uptime
    grep MemAvailable /proc/meminfo
    ps | grep -E "[K]3SysUi|python main[.]py"
    ls -la /dev/dri /dev/rk_dma_heap /dev/rga /dev/mpp_service
    cat /sys/class/graphics/fb0/name /sys/class/graphics/fb0/virtual_size
    grep -i rga /proc/interrupts
    dmesg | grep -i rga | tail -n 15
    printf "\nPanel owner\n"
    cat /tmp/panel.lock/owner 2>/dev/null || :
    printf "\nPanel queue\n"
    cat /tmp/panel.next 2>/dev/null || :
    if [ -s /useremain/tmp/rga/session.log ]; then
        printf "\nRGA session\n"
        tail -n 8 /useremain/tmp/rga/session.log | cut -c 1-240
    fi
    curl -fsS --max-time 4 "http://127.0.0.1:7125/printer/objects/query?print_stats"
'
