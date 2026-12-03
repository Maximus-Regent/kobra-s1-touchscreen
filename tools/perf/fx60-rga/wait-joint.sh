#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the staged session name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
out=results/$name
archive=.build/joint-$name.tar
test -s "$archive" && test -s "$out/staged.sha256"
sha256sum --check --status "$out/staged.sha256"
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=7 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 kobra)
exec 9>.build/panel.lock
flock -n 9
remote="run_name=$name
$(<joint-lease.sh)"

"${ssh_cmd[@]}" 'grep -q "^fx60-rga " /tmp/panel.next 2>/dev/null || printf "fx60-rga %s\n" "$(date +%s)" >> /tmp/panel.next'
printf 'Enqueued fx60-rga, staged session %s\n' "$name" | tee "$out/enqueued.log"
sleep 45
while :; do
    snapshot=$("${ssh_cmd[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next' 2>>"$out/queue.log") || snapshot=
    printf '%s [%s]\n' "$(date +%s)" "$snapshot" >>"$out/queue.log"
    if [[ $snapshot == 'fx60-rga '* && $snapshot != *$'\n'* ]]; then
        rc=0
        "${ssh_cmd[@]}" "$remote" <"$archive" >"$out/printer.tar" 2>>"$out/session.log" || rc=$?
        if [[ $rc != 75 ]]; then break; fi
    fi
    sleep 45
done
if [[ -s $out/printer.tar ]]; then
    mkdir -p "$out/printer"
    tar -xf "$out/printer.tar" -C "$out/printer"
fi
flash=/useremain/tmp/fx60-rga/joint-$name
if [[ -s $out/printer/kernel-after.log ]] && grep -q '^deployed PID ' "$out/session.log"; then
    "${ssh_cmd[@]}" "test ! -L '$flash' && test -f '$flash/session.log' && rm -rf '$flash'"
fi
if [[ $rc != 0 ]]; then exit "$rc"; fi
grep -q '"event": "complete-session"' "$out/session.log"
