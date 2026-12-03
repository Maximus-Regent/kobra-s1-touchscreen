#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-all}
name=${2:-$(date -u +%Y%m%dT%H%M%S)}
remote=/useremain/tmp/fx60-neon
case "$mode" in all|demo|app) ;; *) exit 2 ;; esac
[[ "$name" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
queue="$remote/app/tools/panel_queue.py"
ssh -T kobra "python -B $queue enqueue fx60-neon"
while :; do
    ssh -T kobra "python -B $queue peek fx60-neon" && break
    rc=$?
    if [ "$rc" -ne 75 ]; then exit "$rc"; fi
    sleep 30
done
mkdir -p "results/$name"
set +e
ssh -T kobra "timeout -t 455 sh $remote/app/tools/panel-session.sh $mode $name" 2>&1 |
    tee "results/$name/session.log"
rc=${PIPESTATUS[0]}
scp -qr "kobra:$remote/results/$name/." "results/$name/" || exit 1
exit "$rc"
