#!/bin/sh
set -eu
RUN=/tmp/hotpath
FLASH=/useremain/tmp/hotpath
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
export KOBRA_MOONRAKER=http://127.0.0.1:7199
export KOBRA_FBCON_STATE="$RUN/fbcon"
export TZ='EST5EDT,M3.2.0,M11.1.0'
cd "$FLASH"
mkdir -p "$RUN"

k3() { ps | awk '$5 == "./K3SysUi" {found=1} END{exit !found}'; }
headroom() { awk '/^MemAvailable:/ {print $2}' /proc/meminfo; }
deployed() {
    for pid in $(ps | awk '$5=="python" && $6=="main.py" {print $1}'); do
        if [ "$(readlink "/proc/$pid/cwd")" = "$DEP" ]; then
            echo "$pid"
        fi
    done
}

app= proxy= watchdog= stopped=
stop_arm() {
    if [ -n "$app" ]; then
        kill -TERM "$app" 2>/dev/null || true
        for _ in 1 2; do
            kill -0 "$app" 2>/dev/null || break
            sleep 1
        done
        kill -KILL "$app" 2>/dev/null || true
        wait "$app" 2>/dev/null || true
        app=
        if [ -f "$arm/kms_restore.py" ]; then
            python "$arm/kms_restore.py"
        fi
    fi
}

cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    [ -z "$watchdog" ] || kill -TERM "$watchdog" 2>/dev/null || true
    stop_arm || rc=1
    [ -z "$proxy" ] || kill -TERM "$proxy" 2>/dev/null || true
    rm -f "$RUN/app.pid" "$RUN/ready"
    if [ -n "$stopped" ]; then
        if ! k3; then
            echo 'K3SysUi disappeared; lead recovery required.'
            exit 1
        fi
        (cd "$DEP" && sh app.sh start)
        for _ in $(seq 1 30); do
            set -- $(deployed)
            if [ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null || true)" ]; then
                break
            fi
            sleep 1
        done
        [ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid)" ] || {
            echo 'Deployed app could not be verified; lead recovery required.'
            exit 1
        }
        echo "Verified one deployed app ($1)"
    fi
    [ "$(awk 'NR==1 {print $1}' /tmp/panel.lock/owner)" = hotpath ]
    rm -rf /tmp/panel.lock
    echo "Released hotpath panel hold at $(date +%s)"
    exit "$rc"
}

[ "$(awk 'NR==1 {print $1}' /tmp/panel.lock/owner)" = hotpath ]
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
k3 && [ "$(headroom)" -gt 73728 ] || exit 1
holder=$$
(
    for _ in $(seq 1 390); do
        sleep 1
        if ! k3 || [ "$(headroom)" -le 63488 ]; then
            echo 'Panel memory or stock process guard tripped'
            kill -TERM "$holder"
            exit 1
        fi
    done
    kill -TERM "$holder"
) &
watchdog=$!

set -- $(deployed)
[ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid)" ]
python fakemoon.py >"$RUN/proxy.log" 2>&1 &
proxy=$!
sleep 1
ready=
for _ in 1 2 3 4; do
    kill -0 "$proxy"
    if wget -q -T 4 -O "$RUN/print-state" "$KOBRA_MOONRAKER/printer/objects/query?print_stats=state"; then
        ready=1
        break
    fi
    sleep 1
done
[ -n "$ready" ]
python -c 'import json,sys; assert json.load(sys.stdin)["result"]["status"]["print_stats"]["state"] in ("standby", "cancelled", "complete", "error")' <"$RUN/print-state"
stopped=1
(cd "$DEP" && sh app.sh stop)
for _ in 1 2 3 4 5 6 7 8; do
    [ -n "$(deployed)" ] || break
    sleep 1
done
[ -z "$(deployed)" ]

for trial in base-1 candidate-1 base-2 candidate-2 kms-1 kms-2; do
    arm=${trial%-*}
    rm -f "$RUN/ready" "$RUN/app.pid"
    (cd "$arm" && exec nice -n 10 python ../panel_app.py "$trial") >"$FLASH/$trial.log" 2>&1 &
    app=$!
    for _ in $(seq 1 20); do
        kill -0 "$app"
        [ ! -f "$RUN/ready" ] || break
        sleep 1
    done
    [ -f "$RUN/ready" ] && [ "$app" = "$(cat "$RUN/app.pid")" ]
    case "$arm" in kms) taps=12;; *) taps=14;; esac
    python panel_latency.py "$trial" "$taps" >"$FLASH/$trial-taps.json"
    cat "$FLASH/$trial-taps.json"
    stop_arm
done
