#!/bin/sh
# Run on the printer from the pre-staged track directory.
set -eu
root=${TOUCH_FEEL_DRY_ROOT:-}
U=$root/useremain/tmp/touch-feel
R=$root/tmp/touch-feel
DEP=$root/useremain/home/rinkhals/apps/90-kobra-ui
LOCK=$root/tmp/panel.lock
deployed_pid_file=$root/tmp/kobra-ui-app.pid
export KOBRA_MOONRAKER=${TOUCH_FEEL_DRY_URL:-http://127.0.0.1:7199} KOBRA_TAB=files KOBRA_DIM_AFTER=900
export KOBRA_FBCON_STATE="$R/fbcon" PYTHONDONTWRITEBYTECODE=1
export TZ='EST5EDT,M3.2.0,M11.1.0'
cd "$U"

ma() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
k3() { ps | grep -q '[K]3SysUi'; }
k3_paused() { ps | awk '$4 ~ /^T/ && $5 ~ /K3SysUi/ {found=1} END{exit !found}'; }
deployed_pids() {
    for p in $(ps | awk '$5=="python" && $6=="main.py"{print $1}'); do
        [ "$(readlink "/proc/$p/cwd" 2>/dev/null)" != "$DEP" ] || printf '%s\n' "$p"
    done
}
verified_deployed() {
    set -- $(deployed_pids)
    [ "$#" -eq 1 ] && [ "$1" = "$(cat "$deployed_pid_file" 2>/dev/null)" ]
}

app= proxy= watchdog= variant= stopped=0 probe_failed=0
stop_arm() {
    if [ -n "$app" ]; then
        kill -TERM "$app" 2>/dev/null || true
        if ! python panel_wait.py exit 3 "$app"; then kill -KILL "$app" 2>/dev/null || true; fi
        wait "$app" 2>/dev/null || true
        app=
    fi
    if [ -n "$variant" ] && [ -f "$variant/kms_restore.py" ]; then
        python "$variant/kms_restore.py"
    fi
}

cleanup() {
    code=$?
    trap - EXIT
    trap '' HUP INT TERM
    if [ -n "$watchdog" ]; then kill -TERM "$watchdog" 2>/dev/null || true; fi
    stop_arm || code=1
    if [ -n "$proxy" ]; then kill -TERM "$proxy" 2>/dev/null || true; fi
    rm -f "$R/app.pid" "$R/ready" "$R/request" "$R/request.tmp" "$R/reply" "$R/reply.tmp"
    if [ "$stopped" = 1 ]; then
        k3 || { echo 'Restoration blocked. K3SysUi has disappeared.'; exit 1; }
        sh "$DEP/app.sh" start
        python panel_wait.py pid 20 "$deployed_pid_file" || code=1
        verified_deployed || { echo 'Restoration blocked. Expected exactly one deployed app.'; exit 1; }
        echo "Restored deployed app $(deployed_pids)"
    fi
    if [ "$(awk 'NR==1{print $1}' "$LOCK/owner")" = touch-feel ]; then
        rm -rf "$LOCK"
    fi
    exit "$code"
}

[ "$(awk 'NR==1{print $1}' "$LOCK/owner")" = touch-feel ]
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
k3_paused || { echo 'K3SysUi missing or running'; exit 1; }
[ "$(ma)" -gt 66560 ] || { echo 'Insufficient memory to start'; exit 1; }
mkdir -p "$R" evidence
owner=$$
deadline=$(($(awk 'NR==1{print $2}' "$LOCK/owner") + 382))
(
    while [ "$(date +%s)" -lt "$deadline" ]; do
        sleep 1
        if [ "$(ma)" -lt 63488 ] || ! k3_paused; then
            echo "Panel guard reached at $(ma) KiB"
            p=$(cat "$R/app.pid" 2>/dev/null || true)
            if [ -n "$p" ] && grep -q 'panel_fixture.py' "/proc/$p/cmdline" 2>/dev/null; then
                kill -TERM "$p" 2>/dev/null || true
            fi
            kill -TERM "$owner"
            exit
        fi
    done
    echo 'Panel deadline reached'
    kill -TERM "$owner"
) &
watchdog=$!

verified_deployed
python evdev_info.py >evidence/evdev.json
mjpg=$(ps | awk '$5 ~ /mjpg_streamer/{print $1}')
[ -n "$mjpg" ] || { echo 'Camera streamer missing'; exit 1; }
nice -n 19 python panel_proxy.py >"$R/proxy.log" 2>&1 &
proxy=$!
python panel_wait.py http 20 "$KOBRA_MOONRAKER/touch-feel/ready" "$proxy"
wget -q -T 5 -O "$R/idle.json" "$KOBRA_MOONRAKER/touch-feel/idle"
python - "$R/idle.json" <<'PY'
import json, sys
with open(sys.argv[1]) as f:
    state = json.load(f)['result']['status']['print_stats']['state']
assert state in {'standby', 'complete', 'cancelled', 'error'}, state
PY
stopped=1
deployed_pid=$(cat "$deployed_pid_file")
sh "$DEP/app.sh" stop || true
python panel_wait.py exit 20 "$deployed_pid"
[ -z "$(deployed_pids)" ]

arm() {
    variant="$U/$1"
    label=$2
    rm -f "$R/app.pid" "$R/ready" "$R/request" "$R/reply"
    nice -n 10 python panel_fixture.py "$variant" >"evidence/$label.log" 2>&1 &
    app=$!
    python panel_wait.py app 20 "$R/app.pid" "$app" "$R/ready"
    mode=$(cat "$R/ready")
    echo "$label mode=$mode MemAvailable=$(ma)" | tee "evidence/$label.mode"
    if ! python rp.py fb >"evidence/$label.fb" 2>"evidence/$label.fb.err"; then
        echo "$label framebuffer query failed"
        probe_failed=1
    fi
    if ! timeout -t 38 python panel_rp.py 12 454 38 454 38 .13 >"evidence/$label.lat" 2>"evidence/$label.lat.err"; then
        echo "$label latency probe failed"
        probe_failed=1
    fi
    if ! timeout -t 44 python panel_replay.py >"evidence/$label.csv" 2>"evidence/$label.replay.err"; then
        echo "$label gesture replay failed"
        probe_failed=1
    fi
    stop_arm
}

arm base base1
arm app candidate1
arm base base2
arm app candidate2
exit "$probe_failed"
