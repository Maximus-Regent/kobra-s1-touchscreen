#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
echo "=== LOCK ==="
cat /tmp/panel.lock/owner 2>/dev/null || echo FREE
echo "=== QUEUE ==="
cat /tmp/panel.next 2>/dev/null || echo EMPTY
echo "=== PRINT_STATE ==="
wget -q -T 3 -O - "http://127.0.0.1:7125/printer/objects/query?print_stats=state" 2>/dev/null || echo "UNAVAILABLE"
echo
echo "=== MEM ==="
grep -E "MemTotal|MemFree|MemAvailable|Cached|Buffers|Slab|SReclaimable|SUnreclaim|Cma" /proc/meminfo
echo "=== UPTIME / LOAD ==="
cat /proc/uptime
cat /proc/loadavg
echo "=== K3SysUi / python ==="
ps | grep -E "K3SysUi|main\.py|gklib" | grep -v grep || true
'
