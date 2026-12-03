#!/bin/sh
# review-motion: run on the printer from /useremain/tmp/review-motion/app. Fake + probes under one cleanup trap.
# Args: TRIAL SPEC... where SPEC = build:scenario:mode[:suffix]  (build baseline|candidate, mode fast)
set -eu
cd /useremain/tmp/review-motion/app
trial=$1
shift
lock=/tmp/panel.lock
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
fake_pid= probe_pid= stopped=0 owner=
out="/useremain/tmp/review-motion/trials/$trial"
export KOBRA_MOONRAKER=http://127.0.0.1:7199
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export TZ='EST5EDT,M3.2.0,M11.1.0'
export PYTHONDONTWRITEBYTECODE=1

memory_ok() {
    available=$(awk '$1 == "MemAvailable:" {print $2; exit}' /proc/meminfo)
    if [ -n "$available" ] && [ "$available" -ge 61440 ]; then return 0; fi
    echo "MemAvailable ${available:-unknown} KiB is below the 60 MiB floor" >&2
    return 1
}
stock_exists() { ps | grep -q '[K]3SysUi'; }
normal_app() {
    panel_pid=$(cat /tmp/kobra-ui-app.pid 2>/dev/null) || return 1
    [ "$(readlink "/proc/$panel_pid/cwd" 2>/dev/null)" = "$deployed" ] || return 1
    count=0
    for pid in $(ps | awk '$0 ~ /python main[.]py/ {print $1}'); do
        if [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" = "$deployed" ]; then
            [ "$pid" = "$panel_pid" ] || return 1
            count=$((count + 1))
        fi
    done
    [ "$count" -eq 1 ]
}
cleanup() {
    status=$?
    trap '' HUP INT TERM
    trap - EXIT
    if [ -n "$probe_pid" ]; then kill "$probe_pid" 2>/dev/null || true; wait "$probe_pid" 2>/dev/null || true; fi
    if [ -n "$fake_pid" ]; then kill "$fake_pid" 2>/dev/null || true; wait "$fake_pid" 2>/dev/null || true; fi
    rm -f probe.pid fake.json fake.json.new
    rm -rf /tmp/review-motion
    if [ "$stopped" -eq 1 ] && ! stock_exists; then
        echo 'K3SysUi is missing, so normal app restoration needs the lead' >&2
        status=1
    elif [ "$stopped" -eq 1 ]; then
        (cd "$deployed" && sh app.sh start) >"$out/restore.log" 2>&1 </dev/null || true
        ok=0
        for d in 1 2 3 4 5 6 7 8 9 10; do sleep 3; if normal_app; then ok=1; break; fi; done
        if [ "$ok" -eq 1 ]; then
            echo "Exactly one normal app restored (PID $panel_pid)" | tee -a "$out/restore.log"
        else
            echo 'Normal app restoration could not be verified' | tee -a "$out/restore.log" >&2
            status=1
        fi
    fi
    if [ -n "$owner" ] && [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        rm -rf "$lock"
    fi
    exit "$status"
}

memory_ok || exit 76
stock_exists || { echo 'K3SysUi is missing. Stop and tell the lead.' >&2; exit 1; }
# Atomic: only when our line heads the queue (or queue empty) and the lock is free.
owner=$(python -B panel_queue.py acquire review-motion) || exit 75
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
export MOTION_OWNER="$owner"
echo "Acquired panel lock as $owner"
mkdir -p "$out" /tmp/review-motion
{ date; cat /proc/loadavg; grep MemAvailable /proc/meminfo; } >"$out/printer.txt"
for delay in 1 2 3 4 5 6 7 8; do
    if normal_app; then break; fi
    sleep 3
done
normal_app || { echo 'Expected the normal deployed app to be running' >&2; exit 1; }
reply=$(wget -q -T 4 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state')
printf '%s' "$reply" | grep -Eq '"state": *"(standby|complete|cancelled|error)"' || { echo "printer not idle: $reply" >&2; exit 1; }

python fake_proxy.py >"$out/fake.out" 2>&1 </dev/null &
fake_pid=$!
ready=0
for delay in 1 2 3 4 5 6; do
    sleep 1
    kill -0 "$fake_pid" || break
    if wget -q -T 2 -O - http://127.0.0.1:7199/motion-ready 2>/dev/null | grep -q 'true'; then ready=1; break; fi
done
[ "$ready" -eq 1 ] || { cat "$out/fake.out" >&2; echo 'fake not ready' >&2; exit 1; }
stopped=1
(cd "$deployed" && sh app.sh stop) >"$out/stop.log" 2>&1 || true
if normal_app; then stopped=0; echo 'Deployed panel app did not stop' >&2; exit 1; fi

for spec do
    build=${spec%%:*}; rest=${spec#*:}
    phase=${rest%%:*}; rest2=${rest#*:}
    mode=${rest2%%:*}; suffix=
    case "$rest2" in *:*) suffix="-${rest2#*:}" ;; esac
    case "$mode" in fast) args=--fast ;; *) exit 2 ;; esac
    dest="$out/$build-$phase$suffix"
    mkdir -p "$dest"
    rm -f fake.json fake-posts.log
    memory_ok
    echo "Running $build $phase $mode $suffix ($(date +%T))"
    MOTION_EVIDENCE_DIR="$dest" nice -n 10 python probe.py "$build" "$phase" $args >"$dest/probe.out" 2>&1 </dev/null &
    probe_pid=$!
    printf '%s\n' "$probe_pid" > probe.pid
    code=0
    wait "$probe_pid" || code=$?
    probe_pid=
    cp fake-posts.log "$dest/fake-posts.log" 2>/dev/null || true
    grep MemAvailable /proc/meminfo >> "$dest/probe.out"
    if [ "$code" -ne 0 ]; then cat "$dest/probe.out" >&2; exit "$code"; fi
done
exit 0
