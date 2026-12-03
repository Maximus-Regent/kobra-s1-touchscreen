#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
echo PANEL
cat /tmp/panel.lock/owner /tmp/panel.next 2>/dev/null || :
echo MEMORY
grep -E '^(MemTotal|MemAvailable|SwapTotal):' /proc/meminfo
echo SAFETY
wget -q -T 3 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state'; echo
echo PROCESSES
for f in /proc/[0-9]*/status; do
    p=${f#/proc/}; p=${p%/status}
    awk -v pid="$p" '/^Name:/ {n=$2} /^State:/ {s=$2} /^PPid:/ {par=$2} /^VmRSS:/ {rss=$2} END { if (rss || n ~ /vmcu|vsys|vpss|vrga|vrgn|vlog|irq|ksoft|rknpu/) print pid,par,s,rss,n }' "$f" 2>/dev/null
done
echo CAMERA_AND_APP_PATHS
ls -d /useremain/home/rinkhals/apps/* /useremain/rinkhals/.current/home/rinkhals/apps/* /sys/class/video4linux/video10 /sys/class/backlight/backlight 2>/dev/null
echo SYS_TOOLS
for t in flock ss netstat getconf renice; do command -v "$t" || :; done
SH
