#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
echo "=== VERMAGIC ==="
strings /oem/usr/ko/rga3.ko | grep -E "^vermagic=" | head -n 5
echo "=== LOCK ==="
cat /tmp/panel.lock/owner 2>/dev/null || echo FREE
echo "=== QUEUE ==="
cat /tmp/panel.next 2>/dev/null || echo EMPTY
echo "=== PRINT_STATE ==="
wget -q -T 3 -O - "http://127.0.0.1:7125/printer/objects/query?print_stats=state" 2>/dev/null || echo ERR
echo
echo "=== MEM ==="
grep MemAvailable /proc/meminfo
'
