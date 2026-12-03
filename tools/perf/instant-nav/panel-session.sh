#!/bin/sh
# Runs only from this track's staged copy.
set -eu
tools=$(dirname "$0")
wait_for() { python -B "$tools/panel-wait.py" "$@"; }

if [ "$1" = --dry-run ]; then
    work=$2 port=$3
    [ "$(awk 'NR==1{print $1}' "$work/panel.lock/owner")" = instant-nav ]
    proxy= app=
    trap '[ -z "$app" ] || kill "$app" 2>/dev/null || true; [ -z "$proxy" ] || kill "$proxy" 2>/dev/null || true
          rm -f "$work/panel.lock/owner"; rmdir "$work/panel.lock"' EXIT
    INSTANT_NAV_FIXTURE_DELAY=1.35 INSTANT_NAV_FIXTURE_PORT="$port" python -B "$tools/panel_fixture.py" &
    proxy=$!
    wait_for proxy "$proxy" "http://127.0.0.1:$port/bench-ready"
    python - "$work" <<'PY' &
import os, sys, time
from pathlib import Path
root = Path(sys.argv[1])
time.sleep(.6)
(root / 'app.pid').write_text(str(os.getpid()))
time.sleep(.55)
(root / 'first.flip').write_text('[12345, 1]\n')
(root / 'ready').touch()
time.sleep(30)
PY
    app=$!
    wait_for app "$app" "$work" "$work/first.flip"
    echo 'Dry-run passed: fake lock, delayed HTTP 200, delayed app PID and first scanout'
    exit 0
fi

root=/useremain/tmp/instant-nav
run=/tmp/instant-nav
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
export KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_FBCON_STATE="$run/fbcon"
export TZ='EST5EDT,M3.2.0,M11.1.0'
result="$root/results/$1"
mkdir -p "$run" "$result"
app= probe= proxy= guard= restore=0

stock() { ps | awk '$4 ~ /^T/ && $5 ~ /(^|\/)K3SysUi$/ {found=1} END {exit !found}'; }
memory() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
normal() {
    for entry in /proc/[0-9]*; do
        [ "$(readlink "$entry/cwd" 2>/dev/null)" = "$deployed" ] || continue
        tr '\000' ' ' <"$entry/cmdline" 2>/dev/null | grep -q '^python main.py' && echo "${entry##*/}"
    done
    return 0
}
stop_app() {
    [ -n "$app" ] || return 0
    kill -TERM "$app" 2>/dev/null || true
    wait_for dead "$app" || kill -KILL "$app" 2>/dev/null || true
    wait "$app" 2>/dev/null || true
    app=
    python "$root/app/kms_restore.py"
    rm -f "$run/fbcon"
}
clean() {
    rc=$?
    trap - EXIT
    trap '' INT TERM HUP
    [ -z "$guard" ] || kill "$guard" 2>/dev/null || true
    if [ -n "$probe" ]; then
        kill -TERM "$probe" 2>/dev/null || true
        wait "$probe" 2>/dev/null || true
    fi
    stop_app || rc=1
    [ -z "$proxy" ] || kill "$proxy" 2>/dev/null || true
    if [ -f "$run/app.log" ]; then cp "$run/app.log" "$result/last.app.log"; fi
    rm -f "$run/app.pid" "$run/ready" "$run/preflight" "$run/temperature"
    if [ "$restore" = 1 ]; then
        stock || { echo 'K3SysUi missing. Lead restoration required.'; exit 1; }
        (cd "$deployed" && sh app.sh start)
        wait_for deployed "$deployed" /tmp/kobra-ui-app.pid || exit 1
        echo "Restored exactly one deployed app ($(cat /tmp/kobra-ui-app.pid))"
    fi
    if [ "$(awk 'NR==1{print $1}' /tmp/panel.lock/owner)" = instant-nav ]; then
        rm -rf /tmp/panel.lock
        echo 'Released instant-nav panel lock'
    fi
    exit "$rc"
}

[ "$(awk 'NR==1{print $1}' /tmp/panel.lock/owner 2>/dev/null)" = instant-nav ] || exit 75
trap clean EXIT
trap 'exit 124' INT TERM HUP
stock || { echo 'K3SysUi is missing or not paused'; exit 1; }
[ "$(memory)" -gt 73728 ] || { echo 'Insufficient preflight memory'; exit 1; }
echo "Acquired instant-nav panel lock, $(memory) KiB available"
ps | awk '$5 ~ /(^|\/)(K3SysUi|gklib|mjpg_streamer)$/ { print }' >"$result/services.log"
set -- $(normal)
[ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]
python -B "$root/tools/panel_fixture.py" >"$result/proxy.log" 2>&1 &
proxy=$!
wait_for proxy "$proxy" "$KOBRA_MOONRAKER/bench-ready"
wget -q -T 5 -O "$run/preflight" "$KOBRA_MOONRAKER/bench-real-state"
python -c 'import json; assert json.load(open("/tmp/instant-nav/preflight"))["result"]["status"]["print_stats"]["state"] in ("standby", "complete", "cancelled", "error")'
if dmesg | grep -qE 'Oops|Internal error'; then
    echo 'Kernel oops found, stopping'
    exit 1
fi
leader=$$
(
    for _ in $(seq 1 405); do
        free=$(memory)
        echo "$(date +%s) $free"
        if [ "$free" -le 63488 ] || ! stock; then break; fi
        sleep 1
    done
    kill -TERM "$leader"
) >"$result/health.log" &
guard=$!
restore=1
(cd "$deployed" && sh app.sh stop)
wait_for stopped "$deployed"

arm() {
    label=$1 effect=$2 enabled=$3 count=$4 source=$5
    rm -f "$run/ready" "$run/app.pid" "$run/app.log" "$run/temperature"
    cd "$root/$source"
    is_base=0
    [ "$source" != base ] || is_base=1
    KOBRA_INSTANT_NAV="$enabled" KOBRA_INSTANT_NAV_EFFECT="$effect" KOBRA_INSTANT_NAV_TRACE=1 \
        KOBRA_BASELINE="$is_base" nice -n 10 python -B panel_app.py >"$result/$label.flips" 2>"$result/$label.err" &
    app=$!
    wait_for app "$app" "$run" "$result/$label.flips"
    cd "$result"
    timeout -t 60 nice -n 5 python -B "$root/tools/panel_probe.py" "$label" "$app" "$result/$label.flips" "$count" \
        >"$result/$label.probe" 2>&1 &
    probe=$!
    wait "$probe"
    probe=
    stop_app
    cp "$run/app.log" "$result/$label.app.log"
    if dmesg | grep -qE 'Oops|Internal error'; then
        echo 'Kernel oops found, stopping'
        exit 1
    fi
    echo "Completed $label"
}

arm A1 cut 0 12 base
arm B1 cut 1 12 app
arm A2 cut 0 12 base
arm B2 cut 1 12 app
arm FX-slide slide 1 24 app
arm KMS-control cut 0 24 app
