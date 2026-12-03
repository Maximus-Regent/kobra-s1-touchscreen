#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'sh -s' <<'SH'
base=/useremain/rinkhals/.current
cat "$base/home/rinkhals/apps/30-mjpg-streamer/mjpg_monitor.sh"
echo APP_HELPERS
grep -n '^[a-z_]*app[a-z_]*()' "$base/tools.sh"
echo ENDPOINTS
netstat -ln 2>/dev/null
echo IRQ_NAMES
sed -E 's/^([[:space:]]*[0-9]+:)[[:space:]]*[0-9]+/\1/' /proc/interrupts
echo QUEUE
cat /tmp/panel.lock/owner 2>/dev/null || :
cat /tmp/panel.next 2>/dev/null || :
SH
