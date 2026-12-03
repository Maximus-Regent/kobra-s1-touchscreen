#!/bin/sh
# Run on the printer with /useremain/tmp/render as the current directory.
set -eu

track_dir=$(pwd -P)
case "$track_dir" in
    /useremain/tmp/*/*|/useremain/tmp/) echo "Use a direct child of /useremain/tmp as the track" >&2; exit 2 ;;
    /useremain/tmp/*) ;;
    *) echo "Use /useremain/tmp/<track>" >&2; exit 2 ;;
esac
track=${track_dir##*/}
tools="$track_dir/.bench"
case "$track" in
    *[!a-zA-Z0-9_-]*|panel*) echo "Invalid track name" >&2; exit 2 ;;
esac
if [ "$#" -eq 0 ]; then
    echo "Usage: sh panel-run.sh SESSION [scenarios.py options]" >&2; exit 2
fi
case "$1" in
    *[!a-zA-Z0-9_-]*|"") echo "Invalid session name" >&2; exit 2 ;;
esac
session="/useremain/tmp/$track/bench-results/$1"
shift
if [ -e "$session" ]; then echo "Session already exists: $session" >&2; exit 2; fi
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
queue=/tmp/panel.next
app_pid=
fake_pid=
scenario_pid=
health_pid=
restore=0
session_created=0
owner=

mem_available() {
    awk '$1 == "MemAvailable:" { print $2; exit }' /proc/meminfo
}

find_stock() {
    for comm in /proc/[0-9]*/comm; do
        if read -r name 2>/dev/null < "$comm" && [ "$name" = K3SysUi ]; then
            stock_pid=${comm%/comm}
            stock_pid=${stock_pid##*/}
            if check_stock; then return 0; fi
        fi
    done
    echo "K3SysUi is missing. Stop panel testing and tell the lead." >&2
    return 1
}

check_stock() {
    read -r name 2>/dev/null < "/proc/$stock_pid/comm" && [ "$name" = K3SysUi ] &&
        read -r pid comm state rest 2>/dev/null < "/proc/$stock_pid/stat" && [ "$state" != Z ] && [ "$state" != X ]
}

check_memory() {
    available=$(mem_available)
    if [ "${available:-0}" -lt 71680 ]; then
        echo "Panel preflight needs at least 70 MiB MemAvailable, found ${available:-unknown} KiB." >&2
        return 1
    fi
}

rss() {
    read -r pid 2>/dev/null < "$session/$1.runner-pid" || return 0
    awk '$1 == "VmRSS:" { print $2; exit }' "/proc/$pid/status" 2>/dev/null || true
}

monitor_health() {
    printf 'unix_s\tmem_available_kib\tapp_rss_kib\tfake_rss_kib\tsampler_rss_kib\n'
    while :; do
        available=$(mem_available)
        printf '%s\t%s\t%s\t%s\t%s\n' "$(date +%s)" "$available" "$(rss app)" "$(rss fake)" "$(rss sampler)"
        if ! check_stock; then
            echo "K3SysUi disappeared during the benchmark. Stop panel testing and tell the lead." >&2
        elif [ "${available:-0}" -le 61440 ]; then
            echo "MemAvailable fell to ${available:-unknown} KiB. Aborting the benchmark at the 60 MiB floor." >&2
        else
            sleep 2
            continue
        fi
        kill -TERM "$$"
        return 1
    done
}

check_normal() {
    normal_pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) || return 1
    [ "$(readlink "/proc/$normal_pid/cwd" 2>/dev/null)" = "$deployed" ] &&
        tr '\0' ' ' < "/proc/$normal_pid/cmdline" | grep -q 'python main.py'
}

exactly_one_normal() {
    count=0
    for process in /proc/[0-9]*; do
        [ "$(readlink "$process/cwd" 2>/dev/null)" = "$deployed" ] || continue
        if tr '\0' ' ' 2>/dev/null < "$process/cmdline" | grep -q 'python main.py'; then
            count=$((count + 1))
        fi
    done
    if [ "$count" -ne 1 ]; then
        echo "Expected one deployed app process, found $count." >&2
        return 1
    fi
}

start_normal() {
    check_stock || return 1
    (cd "$deployed" && sh app.sh start) </dev/null >>"$session/restore.log" 2>&1 || true
    tries=0
    while [ "$tries" -lt 35 ]; do
        check_stock || return 1
        sleep 1
        if check_normal && exactly_one_normal; then
            echo "Normal panel app restored (PID $normal_pid)"
            return 0
        fi
        tries=$((tries + 1))
    done
    return 1
}

stop_child() {
    if [ -n "$1" ]; then
        kill "$1" 2>/dev/null || true
        wait "$1" 2>/dev/null || true
    fi
}

cleanup() {
    status=$?
    trap '' HUP INT TERM
    trap - EXIT
    stop_child "$health_pid"
    stop_child "$scenario_pid"
    stop_child "$app_pid"
    stop_child "$fake_pid"
    if [ "$session_created" -eq 1 ]; then rm -f "$session/fake.json" "$session/fake.next.json"; fi
    if [ "$restore" -eq 1 ] && ! start_normal && ! start_normal; then
        if check_stock; then
            echo "Normal panel app did not return after two starts. See $session/restore.log." >&2
        else
            echo "K3SysUi is missing. Restoration needs the lead." >&2
        fi
        status=1
    fi
    if [ -n "$owner" ] && [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        python - "$lock" "$owner" "$tools/last-release" <<'PY' || status=1
import sys
from pathlib import Path
from time import time

lock, owner, last_release = sys.argv[1:]
lock = Path(lock)
owner_file = lock / 'owner'
if owner_file.read_text().strip() == owner:
    Path(last_release).write_text(str(int(time())) + '\n')
    owner_file.unlink()
    lock.rmdir()
PY
    fi
    exit "$status"
}

last_release=$(cat "$tools/last-release" 2>/dev/null || echo 0)
if [ "$(( $(date +%s) - last_release ))" -lt 180 ]; then
    echo "Track $track is in its three-minute cooldown" >&2
    exit 75
fi
panel_busy() {
    echo "Panel in use by $(cat "$lock/owner" 2>/dev/null || echo unknown)" >&2
    exit 75
}
check_queue() {
    queued=
    if [ -e "$queue" ]; then
        read -r queued queued_at 2>/dev/null < "$queue" || true
        if [ "$queued" != "$track" ] && [ -e "$queue" ]; then
            echo "Panel reserved for ${queued:-the reservation queue}" >&2
            exit 75
        fi
    fi
}
check_queue
[ ! -d "$lock" ] || panel_busy
find_stock
check_memory
python -B "$tools/exercise.py" --validate "$@"
tries=0
while ! check_normal; do
    [ ! -d "$lock" ] || panel_busy
    if ! check_stock; then find_stock || exit 1; fi
    if [ "$tries" -ge 35 ]; then
        echo "The deployed panel app did not finish starting. The panel was left untouched." >&2
        exit 1
    fi
    sleep 1
    tries=$((tries + 1))
done
check_queue
check_memory
mkdir "$lock" 2>/dev/null || panel_busy
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
owner="$track $(date +%s)"
printf '%s\n' "$owner" > "$lock/owner"
check_queue
if [ "$queued" = "$track" ]; then
    sed -i '1d' "$queue"
    if [ ! -s "$queue" ]; then rm -f "$queue"; fi
fi
mkdir "$session"
session_created=1
{
    date -u
    uname -m
    python --version
    cat /proc/loadavg
    python - "$tools" <<'PY'
import hashlib
import sys
from pathlib import Path

for path in (Path('main.py'), Path('moon.py'), *sorted(Path(sys.argv[1]).glob('*.py'))):
    with path.open('rb') as stream:
        print(hashlib.file_digest(stream, 'sha256').hexdigest(), path.name)
PY
} > "$session/provenance.txt"
if ! check_normal; then
    echo "Expected the deployed panel app to be running before the benchmark" >&2
    exit 1
fi
find_stock
check_memory
exactly_one_normal
monitor_health > "$session/health.tsv" &
health_pid=$!
(
    cd "$session"
    exec python -B "$tools/verify-moon.py"
) >"$session/fake.out" 2>&1 </dev/null &
fake_pid=$!
printf '%s\n' "$fake_pid" > "$session/fake.runner-pid"
sleep 1
kill -0 "$fake_pid"
(cd "$session" && python -B "$tools/exercise.py" --preflight)

restore=1
(cd "$deployed" && sh app.sh stop) >"$session/stop.log" 2>&1 || true
if check_normal; then
    restore=0
    echo "Deployed panel app did not stop" >&2
    exit 1
fi
(
    unset KOBRA_DEMO KOBRA_TAB KOBRA_DEBUG
    export KOBRA_MOONRAKER=http://127.0.0.1:7199
    export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
    export KOBRA_PERF=${KOBRA_PERF:-1}
    export KOBRA_PERF_PATH="$session/perf.csv" KOBRA_LOG_PATH="$session/app.log"
    export KOBRA_APP_PID_PATH="$session/app.pid"
    export TZ='EST5EDT,M3.2.0,M11.1.0' KOBRA_DIM_AFTER=1800
    exec nice -n 10 python -B "$tools/probe.py"
) >"$session/app.out" 2>&1 </dev/null &
app_pid=$!
printf '%s\n' "$app_pid" > "$session/app.runner-pid"
tries=0
while [ ! -f "$session/app.ready" ]; do
    if [ "$tries" -ge 50 ] || ! kill -0 "$app_pid" 2>/dev/null; then
        echo "Benchmark app did not reach Home. See $session/app.out and app.log." >&2
        exit 1
    fi
    sleep 1
    tries=$((tries + 1))
done
sleep 2
(cd "$session" && exec python -B "$tools/exercise.py" "$@") &
scenario_pid=$!
printf '%s\n' "$scenario_pid" > "$session/sampler.runner-pid"
wait "$scenario_pid"
scenario_pid=
sleep 2
kill -0 "$app_pid"

echo "Traces in $session"
