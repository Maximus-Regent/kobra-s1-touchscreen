#!/bin/sh
# Run staged deterministic rendering cases during one printer panel session.
set -eu
track=/tmp/lvglbuild
flash=/useremain/tmp/lvglbuild
app=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
queue=/tmp/panel.next
session="$flash/$1"
release="$track/.bench/last-release"
cd "$flash"
export PYTHONDONTWRITEBYTECODE=1
ulimit -c 0
owner=
stopped=0

deployed_pids() { sh "$flash/deployed-pids.sh" "$app"; }

check_normal() {
    pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) || return 1
    [ -n "$pid" ] && [ "$(deployed_pids)" = "$pid" ]
}

check_stock_ui() {
    stock_pid=$(ps | awk '/[K]3SysUi/ {print $1; exit}')
    [ -n "$stock_pid" ] && [ "$(cat "/proc/$stock_pid/comm" 2>/dev/null)" = K3SysUi ]
}

restore() {
    status=$?
    trap '' HUP INT TERM
    trap - EXIT
    if [ "$stopped" = 1 ]; then
        if ! check_stock_ui; then
            echo 'K3SysUi is missing. Stopping before app restart and leaving the lock for the lead.' >&2
            exit 1
        fi
        (cd "$app" && sh app.sh start) </dev/null > "$session/restore.log" 2>&1 || true
        sleep 15
        if ! check_normal; then
            (cd "$app" && sh app.sh start) </dev/null >> "$session/restore.log" 2>&1 || true
            sleep 15
        fi
        if ! check_normal; then
            echo 'Could not confirm the deployed app restarted. Panel lock is still held.' >&2
            exit 1
        fi
        printf 'Restored exactly one deployed app as PID %s\n' "$pid" >&2
    fi
    if [ -n "$owner" ] && [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        python - "$lock" "$owner" "$release" <<'PY'
from pathlib import Path
import sys
import time

lock = Path(sys.argv[1])
owner = lock / "owner"
if owner.read_text().strip() == sys.argv[2]:
    Path(sys.argv[3]).write_text(f"{int(time.time())}\n")
    owner.unlink()
    lock.rmdir()
PY
    fi
    exit "$status"
}

last_release=$(cat "$release" 2>/dev/null || echo 0)
if [ "$(( $(date +%s) - last_release ))" -lt 180 ]; then
    echo 'Track lvglbuild is in its three-minute cooldown' >&2
    exit 75
fi
panel_busy() {
    echo "Panel held by $(cat "$lock/owner" 2>/dev/null || echo unknown)" >&2
    exit 75
}
check_queue() {
    queued=
    if [ -s "$queue" ]; then read -r queued queued_at 2>/dev/null < "$queue" || true; fi
    if [ -s "$queue" ] && [ "$queued" != lvglbuild ]; then
        echo "Waiting behind ${queued:-the panel queue}" >&2
        exit 75
    fi
}
check_queue
[ ! -d "$lock" ] || panel_busy
if ! check_stock_ui; then
    echo 'K3SysUi is missing. Panel test will not start.' >&2
    exit 1
fi
export KOBRA_STOCK_UI_PID="$stock_pid"
available=$(awk '/^MemAvailable:/ {print $2; exit}' /proc/meminfo)
if [ "${available:-0}" -le 61440 ]; then
    echo "MemAvailable is ${available:-unknown} KiB. Panel test will not start." >&2
    exit 1
fi
tries=0
while ! check_normal; do
    [ ! -d "$lock" ] || panel_busy
    if [ "$tries" -ge 35 ]; then
        echo 'The deployed app did not finish starting. The panel was left untouched.' >&2
        exit 1
    fi
    sleep 1
    tries=$((tries + 1))
done

check_queue
mkdir "$lock" 2>/dev/null || panel_busy
trap restore EXIT
trap 'exit 130' HUP INT TERM
started=$(date +%s)
owner="lvglbuild $started"
printf '%s\n' "$owner" > "$lock/owner"
check_queue
if [ "$queued" = lvglbuild ]; then
    sed -i '1d' "$queue"
    if [ ! -s "$queue" ]; then rm -f "$queue"; fi
fi
if ! check_normal; then
    echo 'Expected the deployed app to be running before the benchmark' >&2
    exit 1
fi
mkdir "$session"
printf 'Acquired panel with deployed app PID %s\n' "$pid" >&2
# The synthetic benchmark has no Moonraker client and sends no input. This GET
# verifies it is safe to temporarily take over the UI.
python - <<'PY'
import json
from urllib.request import ProxyHandler, build_opener

opener = build_opener(ProxyHandler({}))
url = "http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state"
with opener.open(url, timeout=3) as response:
    status = json.load(response)["result"]["status"]
if status["print_stats"]["state"] not in {"standby", "complete", "cancelled"}:
    raise SystemExit("Printer must be idle before the benchmark")
if status["webhooks"]["state"] != "ready":
    raise SystemExit("Printer backend is not ready")
PY
cat /proc/meminfo > "$session/before-mem.txt"
stopped=1
(cd "$app" && sh app.sh stop) > "$session/stop.log" 2>&1 || true
if [ -n "$(deployed_pids)" ]; then
    stopped=0
    echo 'A deployed panel process survived stop. Leaving the panel untouched for the lead.' >&2
    exit 1
fi

run() {
    if [ "$(( $(date +%s) - started ))" -gt 535 ]; then
        echo 'Ending the benchmark to leave time to restore the app' >&2
        exit 1
    fi
    printf 'Benchmark %s\n' "$*" >&2
    timeout -t 25 -s KILL nice -n 10 python benchmark.py "$@" --frames 36 >> "$session/panel.jsonl"
}

if [ "${2:-full}" = full ]; then
    # Keep each scene together and alternate the order of consecutive pairs.
    for scene in full partial text images; do
        run stock "$scene" --panel --dump-dir "$session/captures"
        run tuned "$scene" --panel --dump-dir "$session/captures"
        run tuned "$scene" --panel
        run stock "$scene" --panel
        run stock "$scene" --panel
        run tuned "$scene" --panel
    done
fi

# Controls for the decoder, rotation and the decoded-image cache.
run stock decode
run tuned decode
run tuned decode
run stock decode
if [ "${2:-full}" = decode ]; then
    cat /proc/meminfo > "$session/after-mem.txt"
    exit
fi
run stock full --panel --rotation 0 --dump-dir "$session/captures"
run tuned full --panel --rotation 0 --dump-dir "$session/captures"
run tuned full --panel --rotation 0
run stock full --panel --rotation 0
run stock images --panel --cache-bytes 2097152
run tuned images --panel --cache-bytes 2097152
run tuned images --panel --cache-bytes 0
run stock images --panel --cache-bytes 0
cat /proc/meminfo > "$session/after-mem.txt"
