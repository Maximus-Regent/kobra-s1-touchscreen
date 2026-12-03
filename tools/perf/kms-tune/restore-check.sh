#!/bin/bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra 'sh -s' <<'REMOTE'
cat /tmp/panel.lock/owner 2>/dev/null || :
grep -E '^(MemAvailable|CmaReleased):' /proc/meminfo
ps | awk '$5 ~ /(^|\/)(K3SysUi|mjpg_streamer|python|sh)$/ && ($5 !~ /python|sh/ || $6 ~ /main\.py|kobra-ui\.sh/) {print}'
for file in /tmp/kobra-ui.pid /tmp/kobra-ui-app.pid; do
    p=$(cat "$file" 2>/dev/null)
    [ -z "$p" ] || printf '%s PID=%s cwd=%s\n' "$file" "$p" "$(readlink "/proc/$p/cwd" 2>/dev/null)"
done
tail -n 12 /tmp/kobra-ui.out 2>/dev/null || :
tail -n 24 /tmp/kms-tune/app.log /useremain/tmp/kms-tune/results/A1.app 2>/dev/null || :
REMOTE
