#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    if [ -d /tmp/panel.lock ]; then cat /tmp/panel.lock/owner; fi
    cat /tmp/panel.next 2>/dev/null || true
    date +%s
    awk "/^MemAvailable:/ {print}" /proc/meminfo
    free -m
    pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null || true)
    if [ -n "$pid" ]; then
        printf "Normal app PID %s: " "$pid"
        readlink "/proc/$pid/cwd" || true
    else
        echo "No normal app PID file"
    fi
'
