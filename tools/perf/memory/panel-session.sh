#!/bin/sh
# Run on the printer. All large data and logs live on flash.
set -eu
R=${MEMORY_PANEL_RUNTIME:-/tmp/memory}
U=${MEMORY_PANEL_ROOT:-/useremain/tmp/memory}
DEP=${MEMORY_PANEL_DEPLOYED:-/useremain/home/rinkhals/apps/90-kobra-ui}
DEP_PID=${MEMORY_PANEL_DEPLOYED_PID:-/tmp/kobra-ui-app.pid}
LOCK=${MEMORY_PANEL_LOCK:-/tmp/panel.lock}
export KOBRA_MOONRAKER=${KOBRA_MOONRAKER:-http://127.0.0.1:7199} KOBRA_CAPTURE_DIR="$U/fixture"
export MEMORY_PROXY_READY="$R/proxy.ready"
export KOBRA_FBCON_STATE="$R/fbcon" PYTHONDONTWRITEBYTECODE=1
export TZ='EST5EDT,M3.2.0,M11.1.0'
mkdir -p "$R" "$U/results"
cd "$U"

ma() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
stock() { ps | awk '/[ ]\.\/K3SysUi([ ]|$)/ {print $1; exit}' | grep -q '[0-9]'; }
deployed() {
    for process in /proc/[0-9]*; do
        [ "$(readlink "$process/cwd" 2>/dev/null)" = "$DEP" ] || continue
        tr '\000' ' ' < "$process/cmdline" 2>/dev/null | grep -Eq '(^|/)python[0-9.]* main.py( |$)' &&
            echo "${process##*/}"
    done
    return 0
}
test_app= proxy= watchdog=
stopped=0

poll_ready() {
    deadline=$(( $(date +%s) + 20 ))
    until "$@"; do
        [ "$(date +%s)" -lt "$deadline" ] || return 1
        busybox usleep 200000
    done
}

exited() {
    ! kill -0 "$1" 2>/dev/null
}

deployed_ready() {
    pid=$(cat "$DEP_PID" 2>/dev/null || true)
    [ -n "$pid" ] && [ "$(deployed)" = "$pid" ]
}

stop_test() {
    [ -n "$test_app" ] || return 0
    kill -TERM "$test_app" 2>/dev/null || true
    if ! poll_ready exited "$test_app"; then
        kill -KILL "$test_app" 2>/dev/null || true
    fi
    wait "$test_app" 2>/dev/null || true
    test_app=
    if [ -f "$U/candidate/kms_restore.py" ]; then
        (cd "$U/candidate" && python kms_restore.py)
    fi
}

cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    [ -z "$watchdog" ] || kill -TERM "$watchdog" 2>/dev/null || true
    stop_test || rc=1
    [ -z "$proxy" ] || kill -TERM "$proxy" 2>/dev/null || true
    if [ "$stopped" = 1 ]; then
        if ! stock; then
            echo 'Restoration blocked because K3SysUi disappeared. Notify the lead.'
            exit 1
        fi
        sh "$DEP/app.sh" start
        if ! poll_ready deployed_ready; then
            echo 'Restoration blocked because exactly one deployed app could not be verified. Notify the lead.'
            exit 1
        fi
        echo "Restored one deployed app, PID $(cat "$DEP_PID")."
    fi
    if [ "$(awk 'NR==1 {print $1}' "$LOCK/owner")" = memory ]; then
        rm -rf "$LOCK"
    fi
    exit "$rc"
}

[ "$(awk 'NR==1 {print $1}' "$LOCK/owner")" = memory ] || exit 75
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
stock || { echo 'K3SysUi absent'; exit 1; }
[ "$(ma)" -gt 73728 ] || { echo "Insufficient MemAvailable after staging: $(ma) KiB"; exit 1; }
echo "Memory panel staged, $(ma) KiB available."

owner=$$
(
    for _ in $(seq 1 385); do
        sleep 1
        if [ "$(ma)" -le 66560 ] || ! stock; then
            echo "Panel memory/stock guard stopped the session at $(ma) KiB."
            pid=$(cat "$R/app.pid" 2>/dev/null || true)
            if [ -n "$pid" ] && tr '\000' ' ' < "/proc/$pid/cmdline" 2>/dev/null |
                grep -Fq "$U/tools/panel_app.py"; then
                kill -TERM "$pid" 2>/dev/null || true
            fi
            kill -TERM "$owner"
            exit 1
        fi
    done
    echo 'Panel deadline reached.'
    kill -TERM "$owner"
) &
watchdog=$!

before=$(cat "$DEP_PID")
[ "$(deployed)" = "$before" ]
ps | awk '$5 ~ /mjpg_streamer/ { print "Camera process during A/B: " $1; found=1 }
          END { if (!found) print "Camera process not found" }'
ps | awk '
    $5 == "./K3SysUi" {print "K3SysUi", $1}
    $5 == "./gklib" {print "gklib", $1}
    $5 ~ /python/ && $0 ~ /moonraker\.py/ {print "moonraker", $1}
' | while read -r name pid; do
    score=$(cat "/proc/$pid/oom_score" 2>/dev/null || echo unavailable)
    echo "$name score before A/B: $score"
done
printf '{}\n' > "$KOBRA_CAPTURE_DIR/capture.json"
rm -f "$MEMORY_PROXY_READY"
python tools/panel_proxy.py > "$U/results/proxy.log" 2>&1 &
proxy=$!
proxy_ready() {
    kill -0 "$proxy" 2>/dev/null && [ "$(cat "$MEMORY_PROXY_READY" 2>/dev/null)" = "$proxy" ]
}
poll_ready proxy_ready || { echo 'Fake Moonraker HTTP readiness timed out.'; exit 1; }
# The fixture's allowlisted preflight verifies the physical printer is idle.
wget -q -T 5 -O "$R/print-state" "$KOBRA_MOONRAKER/__capture/preflight"
python - "$R/print-state" <<'PY'
import json
import sys
with open(sys.argv[1]) as state:
    if json.load(state)['result']['idle'] is not True:
        raise SystemExit('Printer is busy')
PY
stopped=1
sh "$DEP/app.sh" stop
[ -z "$(deployed)" ]

arm() {
    variant=$1
    label=$2
    rm -f "$R/app.pid" "$R/app.ready"
    printf '{}\n' > "$KOBRA_CAPTURE_DIR/capture.json"
    (
        cd "$U/$variant"
        if [ "$variant" = candidate ]; then
            export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-1}"
            echo 250 2>/dev/null > /proc/self/oom_score_adj
        fi
        exec nice -n 10 python "$U/tools/panel_app.py" "$U/$variant" "$label"
    ) > "$U/results/$label.jsonl" 2> "$U/results/$label.err" &
    test_app=$!
    app_ready() {
        kill -0 "$test_app" 2>/dev/null &&
            [ "$(cat "$R/app.pid" 2>/dev/null)" = "$test_app" ] &&
            [ "$(cat "$R/app.ready" 2>/dev/null)" = "$test_app" ]
    }
    poll_ready app_ready || { echo "$label did not render its first ready Home frame."; exit 1; }
    echo "$label initialized, $(ma) KiB available."
    busybox timeout -t 45 python tools/panel-taps.py
    stop_test
    echo "$label completed, $(ma) KiB available."
}

arm baseline baseline-1
arm candidate candidate-1
arm candidate candidate-2
arm baseline baseline-2
