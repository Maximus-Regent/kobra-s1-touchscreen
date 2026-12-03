#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
set -eu
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
ps | awk '$5 == "./K3SysUi" {found=1} END {exit !found}'
ps | awk '$5 == "python" && $6 == "main.py" {print}'
pid=$(cat /tmp/kobra-ui-app.pid)
set -- $(ps | awk '$5 == "python" && $6 == "main.py" {print $1}')
[ "$#" -eq 1 ] && [ "$1" = "$pid" ]
[ "$(readlink "/proc/$pid/cwd")" = "$DEP" ]
if [ -f /tmp/panel.lock/owner ]; then
    [ "$(awk 'NR==1 {print $1}' /tmp/panel.lock/owner)" = hotpath ]
fi
grep MemAvailable /proc/meminfo
echo "Verified exactly one deployed app ($pid)"
rm -rf /tmp/panel.lock
echo "Released hotpath panel hold at $(date +%s)"
SH
