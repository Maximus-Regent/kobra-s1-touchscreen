#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=$PWD/evidence/${1:?evidence directory}
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra 'sh -s' <<'REMOTE' | tar -xf - -C "$out"
set -eu
expected=/useremain/home/rinkhals/apps/90-kobra-ui
results=/useremain/tmp/kms-tune/results
[ "$(cut -d' ' -f1 /tmp/panel.lock/owner)" = kms-tune ]
ps | awk '$4 ~ /^T/ && $5 ~ /(^|\/)K3SysUi$/ {ok=1} END{exit !ok}'
set -- $(ps | awk '$5 ~ /(^|\/)python(3)?$/ && $6 == "main.py" {print $1}')
[ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid)" ]
[ "$(readlink "/proc/$1/cwd")" = "$expected" ]
cmp -s "$results/tunables.before" "$results/tunables.after"
if [ -f /tmp/kms-tune/app.log ]; then cp /tmp/kms-tune/app.log "$results/last.app.log"; fi
printf 'Restored deployed PID %s with K3SysUi paused\n' "$1" >"$results/restored.log"
grep -E '^(MemAvailable|CmaReleased):' /proc/meminfo >>"$results/restored.log"
tar -cf - -C "$results" .
rm -rf /tmp/panel.lock
echo 'Released kms-tune panel lock' >&2
rm -rf /useremain/tmp/kms-tune /tmp/kms-tune
REMOTE
