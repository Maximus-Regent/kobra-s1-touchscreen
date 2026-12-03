#!/bin/sh
# Printer-side lock owner. The widget archive is unpacked only under the lock.
set -eu
export PYTHONDONTWRITEBYTECODE=1
export KOBRA_RESULTS=${KOBRA_RESULTS:-/useremain/tmp/design3d/results}
mode=${1:?session mode}
case $mode in formats|widget) ;; *) exit 2 ;; esac
upload=${KOBRA_UPLOAD_STAGE:-0}
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
deployed_pid_file=/tmp/kobra-ui-app.pid
lock_dir=/tmp/panel.lock
queue_file=/tmp/panel.next
runtime_dir=/tmp/design3d
stage=/useremain/tmp/design3d/staged
dry_root=${KOBRA_PANEL_DRY_ROOT:-}
if [ -n "$dry_root" ]; then
    deployed=$dry_root/deployed
    deployed_pid_file=$dry_root/deployed.pid
    lock_dir=$dry_root/panel.lock
    queue_file=$dry_root/panel.next
    runtime_dir=$dry_root/runtime
    stage=$dry_root/staged
fi
now=$(date +%s)
last=$(cat "$runtime_dir/released" 2>/dev/null || echo 0)
if [ "$((now - last))" -lt 180 ]; then
    echo "design3d cooldown until $((last + 180))" >&2
    exit 75
fi
owner="design3d $now"
deadline=$((now + 540))
next=$(head -n 1 "$queue_file" 2>/dev/null || true)
case "$next" in
    design3d\ *) ;;
    '') [ "$upload" -eq 0 ] || exit 75 ;;
    *) echo "ahead in panel queue: $next"; exit 75 ;;
esac
if [ -n "$dry_root" ]; then stock_comm=$dry_root/stock.comm
else stock_comm=$(grep -Fxl K3SysUi /proc/[0-9]*/comm 2>/dev/null | head -1); fi
if [ -z "$stock_comm" ]; then
    echo 'K3SysUi missing at preflight' >&2
    exit 76
fi
if ! mkdir "$lock_dir" 2>/dev/null; then
    cat "$lock_dir/owner" 2>/dev/null || true
    exit 75
fi
printf '%s\n' "$owner" > "$lock_dir/owner"
if [ -n "$next" ] && [ "$(head -n 1 "$queue_file" 2>/dev/null || true)" = "$next" ]; then
    sed -i 1d "$queue_file"
    if [ ! -s "$queue_file" ]; then rm -f "$queue_file"; fi
fi
echo "acquired $owner"

child=
restore=0
deployed_processes() {
    if [ -n "$dry_root" ]; then
        cat "$deployed_pid_file" 2>/dev/null || true
        return
    fi
    for pid in $(ps | awk '/python main[.]py$/ {print $1}'); do
        if [ "$(readlink "/proc/$pid/cwd" 2>/dev/null || true)" = "$deployed" ] &&
            [ "$(tr '\000' ' ' 2>/dev/null < "/proc/$pid/cmdline" || true)" = 'python main.py ' ]; then
            echo "$pid"
        fi
    done
}
single_deployed() {
    set -- $(deployed_processes)
    echo "deployed UI processes: $*"
    [ "$#" -eq 1 ]
}
stock_alive() {
    [ "$(cat "$stock_comm" 2>/dev/null || true)" = K3SysUi ]
}
wait_deployed() {
    local wanted until_time pids
    wanted=$1
    until_time=$(($(date +%s) + 20))
    while stock_alive; do
        pids=$(deployed_processes)
        if [ "$wanted" = stopped ] && [ -z "$pids" ]; then return 0; fi
        if [ "$wanted" = running ] && [ -n "$pids" ] &&
            [ "$(cat "$deployed_pid_file" 2>/dev/null || true)" = "$pids" ]; then return 0; fi
        [ "$(date +%s)" -lt "$until_time" ] || return 1
        sleep 0.2 2>/dev/null || usleep 200000 || return 1
    done
    return 1
}
cleanup() {
    rc=$?
    trap - EXIT HUP INT TERM
    if [ -n "$child" ]; then kill "$child" 2>/dev/null || true; wait "$child" 2>/dev/null || true; fi
    rm -f "$runtime_dir/fake.json" "$runtime_dir/fake.new" "$runtime_dir/app.pid"
    if [ "$restore" -eq 1 ]; then
        if ! stock_alive; then
            echo 'K3SysUi disappeared. Lock retained for the lead.' >&2
            exit 1
        fi
        if [ -n "$(deployed_processes)" ]; then
            echo 'The original deployed app survived its supervisor stop. Lock retained for the lead.' >&2
            exit 1
        fi
        (cd "$deployed" && sh app.sh start) || rc=1
        if ! wait_deployed running; then
            echo 'Normal app did not restart. Lock retained.' >&2
            exit 1
        fi
        if ! stock_alive; then
            echo 'K3SysUi disappeared during restoration. Lock retained for the lead.' >&2
            exit 1
        fi
        single_deployed || exit 1
        echo "restored one deployed app $(deployed_processes)"
    fi
    if [ "$(cat "$lock_dir/owner")" = "$owner" ]; then
        if [ -d "$runtime_dir" ]; then date +%s > "$runtime_dir/released"; fi
        rm -rf "$lock_dir"
        echo 'released design3d lock'
    fi
    exit "$rc"
}
memory_check() {
    if ! stock_alive; then
        echo 'Aborting panel test: K3SysUi is missing' >&2
        return 1
    fi
    available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
    sample_time=$(date +%s)
    printf '%s %s %s KiB\n' "$sample_time" "$1" "${available:-unknown}" >> "$KOBRA_RESULTS/memory.log"
    if [ "$sample_time" -ge "$deadline" ]; then
        echo 'Stopping panel tests to allow time for supervisor restoration' >&2
        return 1
    fi
    if [ -z "$available" ] || [ "$available" -le 61440 ]; then
        echo "Aborting panel test: MemAvailable is ${available:-unknown} KiB (need more than 61440)" >&2
        return 1
    fi
}
guarded() {
    local limit label elapsed status failure
    limit=$1; label=$2; shift 2
    memory_check "$label-start" || return 76
    "$@" &
    child=$!
    elapsed=0
    while kill -0 "$child" 2>/dev/null; do
        failure=0
        if ! memory_check "$label"; then
            failure=76
        elif [ "$elapsed" -ge "$limit" ]; then
            failure=124
        fi
        if [ "$failure" -ne 0 ]; then
            kill "$child" 2>/dev/null || true
            wait "$child" 2>/dev/null || true
            child=
            echo "Stopped $label after $elapsed seconds" >&2
            return "$failure"
        fi
        sleep 1
        elapsed=$((elapsed + 1))
    done
    if wait "$child"; then status=0; else status=$?; fi
    child=
    return "$status"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$runtime_dir" "$KOBRA_RESULTS"
cd "$runtime_dir"
memory_check pre-stop
single_deployed || { echo 'Expected exactly one deployed UI' >&2; exit 1; }
if [ -n "$dry_root" ]; then state=standby
else
    state=$(wget -q -T 5 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state' |
        sed -n 's/.*"state": *"\([a-z]*\)".*/\1/p')
fi
case "$state" in
    standby|complete|cancelled|error) ;;
    *) echo "Panel test requires an idle machine, got ${state:-unknown}" >&2; exit 1 ;;
esac
if [ "$upload" -eq 1 ]; then
    mkdir -p "$stage"
    exec 3<&0
    guarded 75 stage sh -c 'exec tar -xf - -C "$1" <&3' sh "$stage"
    exec 3<&-
    cd "$stage/app"
    ln -sfn "$stage/assets" assets
    export KOBRA_HERO_DIR="$stage/pack"
    if grep -nE 'kobra-ui-app[.]pid|kobra-ui[.]log' ./*.py ./*.sh; then exit 1; fi
    memory_check staged
fi
normal_pid=$(deployed_processes)
if [ -z "$normal_pid" ] || [ "$(cat "$deployed_pid_file" 2>/dev/null || true)" != "$normal_pid" ]; then
    echo 'The supervisor PID file does not identify the sole deployed UI. Leaving it running.' >&2
    exit 1
fi
restore=1
(cd "$deployed" && sh app.sh stop)
if ! wait_deployed stopped; then
    echo 'The deployed UI did not stop. No tests started.' >&2
    exit 1
fi
if [ "${KOBRA_TEST_TAP_ONLY:-0}" = 1 ]; then
    export KOBRA_LOCK_OWNER="$lock_dir/owner" KOBRA_RUNTIME_DIR="$runtime_dir"
    guarded 100 tap-dispatch sh "$stage/app/tap-dispatch.sh" "$deployed/fonts"
elif [ "$mode" = formats ]; then
    bench() {
        key=$1; shift
        rc=0
        guarded 22 "$key" nice -n 10 python bench_formats.py "$@" > "$KOBRA_RESULTS/$key.log" 2>&1 || rc=$?
        cat "$KOBRA_RESULTS/$key.log"
        if [ "$rc" -eq 76 ]; then exit "$rc"; fi
        if [ "$rc" -ne 0 ]; then echo "FAILED $key" >&2; fi
    }
    for fmt in png xrgb8888 rgb888 rgb565 xrgb8888-zlib rgb565-zlib; do
        bench "$fmt" "$fmt"
    done
    bench png-cache-sweep png --cache 8
    bench png-cache-hot png --cache 8 --hot
    bench a8 xrgb8888-zlib --mask a8
    bench argb8888 xrgb8888-zlib --mask argb8888
else
    . ./widget-session.sh
fi
