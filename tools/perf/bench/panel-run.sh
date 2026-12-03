#!/bin/sh
# Printer-side lifecycle. The caller stages the job and collects it after restoration.
set -eu

runtime=$(pwd -P)
job=$1
order=$2
shift 2
track_dir=${runtime%/*}
track=${track_dir##*/}
case "$runtime" in /tmp/"$track"/bench-*) ;; *) exit 2 ;; esac
[ "$job" = "/useremain/tmp/$track/${runtime##*/}" ] || exit 2
tools="$runtime/tools"
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
owner=
restore=0
unsafe_stop=0
app_pid=
host_pid=
health_pid=
run=
stock_pid=

state() {
    python -B "$tools/panel_state.py" "$@"
}

memory() {
    awk '$1 == "MemAvailable:" { print $2; exit }' /proc/meminfo
}

uptime_seconds() {
    awk '{ print int($1); exit }' /proc/uptime
}

stock_ok() {
    read -r name 2>/dev/null < "/proc/$stock_pid/comm" && [ "$name" = K3SysUi ] &&
        read -r pid comm proc_state rest 2>/dev/null < "/proc/$stock_pid/stat" && [ "$proc_state" = T ]
}

find_stock() {
    for comm in /proc/[0-9]*/comm; do
        if read -r name 2>/dev/null < "$comm" && [ "$name" = K3SysUi ]; then
            stock_pid=${comm%/comm}
            stock_pid=${stock_pid##*/}
            if stock_ok; then return; fi
        fi
    done
    echo "STOP: K3SysUi is missing or is no longer paused. Tell the lead." >&2
    return 1
}

preflight_memory() {
    available=$(memory)
    if [ "$available" -lt 71680 ]; then
        echo "Panel preflight requires 70 MiB available; found $available KiB." >&2
        return 1
    fi
}

rss() {
    read -r pid 2>/dev/null < "$job/$1.pid" || return 0
    awk '$1 == "VmRSS:" { print $2; exit }' "/proc/$pid/status" 2>/dev/null || true
}

monitor_health() {
    printf 'unix_s\tmem_available_kib\tapp_rss_kib\tbench_host_rss_kib\n'
    while :; do
        available=$(memory)
        printf '%s\t%s\t%s\t%s\n' "$(date +%s)" "$available" "$(rss app)" "$(rss host)"
        if ! stock_ok; then
            echo "STOP: K3SysUi disappeared or resumed. Tell the lead." >&2
        elif [ "$available" -le 61440 ]; then
            echo "STOP: MemAvailable reached the 60 MiB floor ($available KiB)." >&2
        elif [ "$(uptime_seconds)" -ge "$active_deadline" ]; then
            echo "STOP: panel slot reached its benchmark deadline." >&2
        else
            sleep 2
            continue
        fi
        kill -TERM "$$"
        return 1
    done
}

stop_child() {
    if [ -n "$1" ]; then
        kill "$1" 2>/dev/null || true
        n=0
        while kill -0 "$1" 2>/dev/null && [ "$n" -lt 3 ]; do
            sleep 1
            n=$((n + 1))
        done
        if [ "$n" -ge 3 ]; then kill -KILL "$1" 2>/dev/null || true; fi
        wait "$1" 2>/dev/null || true
    fi
}

finish_app() {
    stop_child "$app_pid"
    app_pid=
    if [ -n "$run" ]; then
        for file in app.pid app.log app.log.1 perf.csv; do
            if [ -f "$runtime/$file" ]; then mv "$runtime/$file" "$run/$file"; fi
        done
    fi
    rm -f "$job/app.pid"
}

restore_normal() {
    stock_ok || return 1
    if [ "$unsafe_stop" -ne 0 ]; then return 1; fi
    if state normal "$stock_pid"; then return 0; fi
    # Never restart over a surviving app, supervisor, or other grab owner.
    state stopped "$stock_pid" || return 1
    echo "Starting deployed app once"
    (cd "$deployed" && sh app.sh start) </dev/null >>"$job/restore.log" 2>&1 || true
    until_time=$(( $(uptime_seconds) + 90 ))
    while [ "$(uptime_seconds)" -lt "$until_time" ]; do
        stock_ok || return 1
        if state normal "$stock_pid" >"$job/normal.check" 2>&1; then
            cat "$job/normal.check"
            return 0
        fi
        sleep 2
    done
    cat "$job/normal.check" >&2
    return 1
}

cleanup() {
    cleanup_status=$?
    trap '' HUP INT TERM
    trap - EXIT
    set +e
    stop_child "$health_pid"
    stop_child "$host_pid"
    finish_app
    rm -f "$job/fake.json" "$job/fake.next.json"
    if [ -n "$owner" ]; then
        if [ "$restore" -eq 1 ] && ! restore_normal >>"$job/restore.log" 2>&1; then
            if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
                printf 'BROKEN %s %s restoration-unverified\n' "$track" "$(date +%s)" > "$lock/owner"
            fi
            echo "STOP: NORMAL APP RESTORE FAILED. PANEL LOCK RETAINED. LEAD MUST INTERVENE." >&2
            cat "$job/restore.log" >&2
            exit 1
        fi
        if [ "$(cat "$lock/owner" 2>/dev/null)" != "$owner" ]; then
            echo "STOP: panel lock ownership changed before cleanup. Tell the lead." >&2
            exit 1
        fi
        if [ "$restore" -eq 1 ]; then cat "$job/restore.log"; fi
        python -B - "$lock" "$owner" <<'PY' || exit 1
import sys
from pathlib import Path

lock = Path(sys.argv[1])
owner_file = lock / 'owner'
if owner_file.read_text().strip() != sys.argv[2]:
    raise SystemExit('STOP: lock owner changed during release')
owner_file.unlink()
try:
    lock.rmdir()
except OSError:
    owner_file.write_text(sys.argv[2] + '\n')
    raise
PY
    fi
    exit "$cleanup_status"
}

# Look before preflight so an active peer's stopped app doesn't turn normal contention into an error.
python -B "$tools/panel_queue.py" peek "$track" || exit $?
preflight_memory
find_stock
state normal "$stock_pid" || { [ ! -d "$lock" ] || exit 75; exit 1; }
python -B "$tools/scenarios.py" --preflight
python -B "$tools/panel_queue.py" take "$track" >"$job/owner" || exit $?
owner=$(cat "$job/owner")
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
active_deadline=$(( $(uptime_seconds) + 485 ))
slot="$track/${runtime##*/}/${owner#* }"
find_stock
printf '%s\n' "$stock_pid" >"$job/stock.pid"
preflight_memory
state normal "$stock_pid"
restore=1
(cd "$deployed" && sh app.sh stop) >"$job/stop.log" 2>&1 || true
tries=0
while ! state stopped "$stock_pid"; do
    if [ "$tries" -ge 5 ]; then unsafe_stop=1; exit 1; fi
    tries=$((tries + 1))
    sleep 1
done

monitor_health >"$job/health.tsv" &
health_pid=$!
(cd "$job" && exec python -B "$tools/bench_host.py") >"$job/fake.out" 2>&1 </dev/null &
host_pid=$!
printf '%s\n' "$host_pid" >"$job/host.pid"
tries=0
until [ -f "$job/host.ready" ]; do
    if [ "$tries" -ge 10 ] || ! kill -0 "$host_pid" 2>/dev/null; then
        echo "Fake Moonraker helper did not start. See $job/fake.out." >&2
        exit 1
    fi
    sleep 1
    tries=$((tries + 1))
done

run_arm() {
    spec=$1
    shift
    arm=$(printf '%s' "$spec" | cut -d: -f1)
    source=$(printf '%s' "$spec" | cut -d: -f2)
    instrument=$(printf '%s' "$spec" | cut -d: -f3)
    native=$(printf '%s' "$spec" | cut -d: -f4)
    if [ "$arm" = hook ]; then
        set -- --touch 52,126 --roi 122,64,650,294 --seconds 3
    fi
    run="$job/$arm"
    mkdir "$run" "$job/cache-$arm"
    printf '%s\n' "$source" > "$run/source"
    ln -sfn "$job/cache-$arm" "$runtime/$source/cache"
    rm -f "$runtime/$source/.skip-once" "$job/fake.json"
    uptime=$(uptime_seconds)
    {
        date -u
        uname -m
        python --version
        echo "slot: $slot"
        printf 'uptime: '; cat /proc/uptime
        if [ "$uptime" -lt 900 ]; then echo 'UNSTABLE: printer uptime below 15 minutes'; fi
        cat "$runtime/$source/source.sha256"
    } >"$run/provenance.txt"
    (
        cd "$runtime/$source"
        unset KOBRA_DEMO KOBRA_TAB KOBRA_DEBUG
        export KOBRA_MOONRAKER=http://127.0.0.1:7199
        export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
        export KOBRA_BENCH_OWNER="$owner" KOBRA_BENCH_RUN="$run"
        export KOBRA_APP_PID_PATH="$runtime/app.pid" KOBRA_PERF_PATH="$runtime/perf.csv"
        export KOBRA_PERF="$instrument" TZ='EST5EDT,M3.2.0,M11.1.0' KOBRA_DIM_AFTER=1800
        if [ "$native" = native ]; then
            exec nice -n 10 python -B "$tools/bench_app.py" --native-hook
        fi
        exec nice -n 10 python -B "$tools/bench_app.py"
    ) >"$run/app.out" 2>&1 </dev/null &
    app_pid=$!
    printf '%s\n' "$app_pid" >"$job/app.pid"
    tries=0
    until [ -f "$run/app.ready" ]; do
        if [ "$tries" -ge 50 ] || ! kill -0 "$app_pid" 2>/dev/null; then
            echo "Benchmark app did not reach Home. See $run/app.out." >&2
            return 1
        fi
        sleep 1
        tries=$((tries + 1))
    done
    (cd "$run" && state bench)
    printf '%s\000' "$run" "$slot" "$arm" "$instrument" "$job/cache-$arm" "$uptime" "$@" >"$job/sampler.next"
    mv "$job/sampler.next" "$job/sampler.request"
    until [ -f "$run/sampler.status" ]; do
        kill -0 "$host_pid"
        kill -0 "$app_pid"
        sleep 1
    done
    if [ "$(cat "$run/sampler.status")" != 0 ]; then
        echo "Scenario capture failed. See $job/fake.out." >&2
        return 1
    fi
    sleep 1
    (cd "$run" && state bench)
    finish_app
    state stopped "$stock_pid"
    if [ -s "$job/fake-posts.log" ]; then
        echo "Fake Moonraker swallowed command requests. See fake-posts.log." >&2
        return 1
    fi
    if grep -q 'BENCH GUARD:' "$run/app.out"; then
        echo "Benchmark app attempted a guarded operation. See $run/app.out." >&2
        return 1
    fi
    if [ "$instrument" = 1 ] && [ ! -s "$run/perf.csv" ]; then
        echo "Missing enabled profiler trace. See $run/app.log." >&2
        return 1
    fi
}

for arm in $order; do
    run_arm "$arm" "$@"
done
echo "Panel measurements complete"
