#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
bash reboot-preflight.sh
mkdir -p results
exec 9>results/waiter.lock
flock -n 9
python3 stock-source.py stock-boot.py | python3 -c '
import ast, sys
calls = [node.value.func.id for node in ast.parse(sys.stdin.read()).body
         if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)]
assert calls == ["boot_once"], calls'
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'flock -x /tmp sh -s' <<'SH'
set -e
[ ! -d /tmp/panel.lock ]
if ! grep -q '^stockload ' /tmp/panel.next 2>/dev/null; then
    printf 'stockload %s\n' "$(date +%s)" >> /tmp/panel.next
fi
SH
bash /home/z/kobra/scratch/lead/qhead.sh stockload
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'flock -x /tmp sh -s' >results/stock-boot-owner <<'SH'
set -e
[ ! -d /tmp/panel.lock ]
case "$(head -1 /tmp/panel.next)" in stockload\ *) ;; *) exit 1 ;; esac
mkdir /tmp/panel.lock
now=$(date +%s)
printf 'stockload %s\n' "$now" > /tmp/panel.lock/owner
printf '%s\n' "$now"
SH
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'cat /tmp/panel.next 2>/dev/null' >results/stock-boot-queue
if ! python3 stock-source.py stock-boot.py |
    ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'python -' >results/stock-boot.jsonl 2>results/stock-boot.log; then
    grep -q '"reboot": "issuing once"' results/stock-boot.jsonl || exit 2
fi
grep -q '"reboot": "issuing once"' results/stock-boot.jsonl
before=$(python3 -c 'import json; print(json.loads(open("results/stock-boot.jsonl").readline())["boot_id"])')
[[ "$before" =~ ^[0-9a-f-]{36}$ ]]
start=$SECONDS
sleep 12
while (( SECONDS - start < 300 )); do
    if ssh -o BatchMode=yes -o ConnectTimeout=4 kobra "
        boot=\$(cat /proc/sys/kernel/random/boot_id) || exit 2
        [ \"\$boot\" != '$before' ] || exit 2
        mkdir /tmp/panel.lock 2>/dev/null || exit 3
        printf 'stockload %s\\n' \"\$(date +%s)\" > /tmp/panel.lock/owner
        printf 'boot id %s uptime ' \"\$boot\"; cat /proc/uptime
        " >results/stock-boot-post.log 2>/dev/null; then
        exit 0
    else
        rc=$?
        [ "$rc" -ne 3 ] || { echo 'Booted, but another owner has the panel' >&2; exit 3; }
    fi
    sleep 10
done
echo 'No new boot with SSH after five minutes' >&2
exit 4
