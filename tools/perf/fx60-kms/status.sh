#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    echo "Lock owner"
    cat /tmp/panel.lock/owner 2>/dev/null || :
    echo "Queue"
    cat /tmp/panel.next 2>/dev/null || :
    grep MemAvailable /proc/meminfo
    ps | grep -E "K3SysUi|python main.py" | grep -v grep
    curl -fsS --max-time 4 "http://127.0.0.1:7125/printer/objects/query?print_stats=state"
    ls -l /dev/dri/card0 /usr/lib/libdrm.so* 2>/dev/null || :
'
