#!/bin/bash
# Stage and benchmark without replacing the deployed app or installed binding.
set -euo pipefail
cd "$(dirname "$0")"
printer=${PRINTER_SSH:-kobra}
session=${1:-synthetic1}
[[ $session =~ ^synthetic[a-zA-Z0-9_-]*$ ]] || { echo 'Use a session name beginning with synthetic' >&2; exit 2; }
prequeued=0
cases=full
for option in "${@:2}"; do
    case "$option" in
        --prequeued) prequeued=1 ;;
        --controls) cases=controls ;;
        --decode-only) cases=decode ;;
        *) exit 2 ;;
    esac
done
out=results/$session
work=${LVGL_WORK:-$HOME/lvglbuild-work}
[[ ! -e $out ]] || { echo "$out already exists" >&2; exit 2; }
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 "$printer")
remote=/tmp/lvglbuild
flash=/useremain/tmp/lvglbuild
python3 make_fixtures.py
mkdir -p "$work"
exec 9>"$work/panel-run.lock"
flock -n 9 || { echo 'Another synthetic session is running' >&2; exit 75; }

"${ssh_cmd[@]}" "set -e; test ! -L '$remote'; test ! -L '$remote/.bench'; test ! -L '$flash'; test ! -e '$flash/$session'; mkdir -p '$flash' '$remote/.bench'"
tar -cf - benchmark.py panel-session.sh deployed-pids.sh fixtures | "${ssh_cmd[@]}" "tar -xf - -C '$flash'"
tar -cf - -C artifacts tuned | "${ssh_cmd[@]}" "tar -xf - -C '$flash'"
"${ssh_cmd[@]}" "cd '$flash' && sh -n panel-session.sh && timeout -t 1 true"

while ! "${ssh_cmd[@]}" 'last=$(cat /tmp/lvglbuild/.bench/last-release 2>/dev/null || echo 0)
    [ "$(( $(date +%s) - last ))" -ge 180 ]'; do
    sleep 30
done
if (( prequeued )); then
    while ! "${ssh_cmd[@]}" 'grep -q "^lvglbuild " /tmp/panel.next 2>/dev/null'; do
        sleep 30
    done
else
    "${ssh_cmd[@]}" 'if ! grep -q "^lvglbuild " /tmp/panel.next 2>/dev/null; then
        echo "lvglbuild $(date +%s)" >> /tmp/panel.next
    fi
    cat /tmp/panel.next'
fi

while :; do
    status=0
    "${ssh_cmd[@]}" "cd '$flash'; nohup sh panel-session.sh '$session' '$cases' >'$flash/$session.log' 2>&1 </dev/null
        status=\$?; cat '$flash/$session.log'; exit \$status" || status=$?
    [[ $status == 75 ]] || break
    sleep 30
done

if "${ssh_cmd[@]}" "test -d '$flash/$session'"; then
    mkdir -p "$out"
    "${ssh_cmd[@]}" "tar -cf - -C '$flash' '$session'" | tar -xf - -C results
    "${ssh_cmd[@]}" "cat '$flash/$session.log'" > "$out/session.log"
fi
exit "$status"
