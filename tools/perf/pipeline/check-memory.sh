#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    grep -E "^(MemTotal|MemFree|MemAvailable|Shmem|Cached|SReclaimable):" /proc/meminfo
    df -k /tmp /useremain
    du -sk /tmp/pipeline 2>/dev/null || true
    echo owner; cat /tmp/panel.lock/owner 2>/dev/null || true
    echo queue; cat /tmp/panel.next 2>/dev/null || true
'
