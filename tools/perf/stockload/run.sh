#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
case "${1:-}" in profile|services|small-services|tail|k3) ;; *) exit 2 ;; esac
mkdir -p results
exec 9>results/waiter.lock
flock -n 9 || { echo 'A stockload waiter or run is active' >&2; exit 1; }

release_unstarted() {
    ssh -o BatchMode=yes -o ConnectTimeout=5 kobra \
        "[ \"\$(cat /tmp/panel.lock/owner 2>/dev/null)\" = 'stockload $claim' ] &&
         [ ! -e /tmp/stockload/active ] && [ ! -e /tmp/panel.lock/stockload-await-lead ] &&
         rm -r -- /tmp/panel.lock" || :
}

while :; do
    panel=$(ssh -o BatchMode=yes -o ConnectTimeout=5 kobra \
        'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next' 2>/dev/null || :)
    printf '%s\n' "$panel" >"results/$1.queue"
    if [[ "$panel" == stockload\ * && "$panel" != *$'\n'* ]] && claim=$(bash claim.sh); then
        [[ "$claim" =~ ^[0-9]+$ ]] || exit 2
        break
    fi
    sleep 45
done

trap release_unstarted EXIT
bash stage.sh
ssh -o BatchMode=yes -o ServerAliveInterval=10 -o ServerAliveCountMax=3 kobra \
    "cd /tmp/stockload && PYTHONDONTWRITEBYTECODE=1 python runner.py $1 $claim" \
    >"results/$1.jsonl" 2>"results/$1.log"
trap - EXIT
