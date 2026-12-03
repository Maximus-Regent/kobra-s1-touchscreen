#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
session=${1:?Supply a new result directory name}
[[ $session =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
out="results/$session"
[[ ! -e $out ]]
mkdir -p "$out"
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
flash=/useremain/tmp/rga
remote=/tmp/rga
exec 9>.panel-run.lock
flock -n 9

"${ssh_cmd[@]}" "set -e; test ! -L '$flash'; test ! -L '$remote'; mkdir -p '$flash' '$remote'"
tar -cf - panel.py kms_panel.py kms_display.py panel-session.sh panel_queue.py |
    "${ssh_cmd[@]}" "tar -xf - -C '$flash'"
tar -cf - -C artifacts fb_rga.so | "${ssh_cmd[@]}" "tar -xf - -C '$flash'"
"${ssh_cmd[@]}" "cd '$flash'; sh -n panel-session.sh; timeout -t 1 true"
"${ssh_cmd[@]}" "cd '$flash'; python panel_queue.py enqueue rga && cat /tmp/panel.next"

while :; do
    status=0
    "${ssh_cmd[@]}" "cd '$flash'; nohup sh panel-session.sh >'$flash/session.log' 2>&1 </dev/null
        status=\$?; cat '$flash/session.log'; exit \$status" || status=$?
    [[ $status == 75 ]] || break
    sleep 20
done | tee "$out/session.log"

# Collect even after a failed probe, for evidence. Only remove staged files
# after our session yielded the panel and the kernel stayed reachable.
"${ssh_cmd[@]}" "cd '$flash'; tar -cf - dmesg-before.txt dmesg-after.txt irq-before.txt irq-after.txt stop.log restore.log 2>/dev/null || true" |
    tar -xf - -C "$out" || true
if grep -q '^Released panel lock$' "$out/session.log"; then
    "${ssh_cmd[@]}" "rm -f '$flash/panel.py' '$flash/kms_panel.py' '$flash/kms_display.py' '$flash/panel-session.sh' '$flash/panel_queue.py' '$flash/fb_rga.so' '$flash/session.log' '$flash/dmesg-before.txt' '$flash/dmesg-after.txt' '$flash/irq-before.txt' '$flash/irq-after.txt' '$flash/stop.log' '$flash/restore.log'; python -c 'from pathlib import Path; [(p.rmdir() if p.is_dir() and not any(p.iterdir()) else None) for p in map(Path, [\"$flash\", \"$remote\"])]'"
fi
grep -q '^Panel run complete$' "$out/session.log"
