#!/bin/sh
# Run under the motion flash directory, with the fake and app under one cleanup trap.
set -eu
cd /useremain/tmp/motion/app
trial=$1 variant=$2
shift 2
lock=/tmp/panel.lock
reservation=/tmp/panel.next
owner="motion $(date +%s)"
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
fake_pid= probe_pid= stopped=0
out="/useremain/tmp/motion/trials/$trial/$variant"
export KOBRA_MOONRAKER=http://127.0.0.1:7199
export NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export TZ='EST5EDT,M3.2.0,M11.1.0'
export MOTION_OWNER="$owner"
export PYTHONDONTWRITEBYTECODE=1

memory_ok() {
    available=$(awk '$1 == "MemAvailable:" {print $2; exit}' /proc/meminfo)
    if [ -n "$available" ] && [ "$available" -ge 61440 ]; then return 0; fi
    echo "MemAvailable ${available:-unknown} KiB is below the 60 MiB floor" >&2
    return 1
}

stock_exists() {
    ps | grep -q '[K]3SysUi'
}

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
    if [ "$stopped" -eq 1 ] && ! stock_exists; then
        echo 'K3SysUi is missing, so normal app restoration needs the lead' >&2
        status=1
    elif [ "$stopped" -eq 1 ]; then
        (cd "$deployed" && sh app.sh start) >"$out/restore.log" 2>&1 </dev/null || true
        sleep 15
        if normal_app; then
            echo "Exactly one normal app restored (PID $panel_pid)"
        else
            echo 'Normal app restoration could not be verified' >&2
            status=1
        fi
    fi
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        rm -rf "$lock"
    fi
    exit "$status"
}

reserved_track() {
    track=
    if [ -s "$reservation" ]; then read -r track stamp < "$reservation" || true; fi
    printf '%s' "$track"
}

next=$(reserved_track)
if [ -n "$next" ] && [ "$next" != motion ]; then
    echo "Panel reserved for $next" >&2
    exit 75
fi
memory_ok || exit 76
stock_exists || { echo 'K3SysUi is missing. Stop and tell the lead.' >&2; exit 1; }
if ! mkdir "$lock" 2>/dev/null; then
    echo "Panel in use by $(cat "$lock/owner" 2>/dev/null || echo unknown)" >&2
    exit 75
fi
printf '%s\n' "$owner" > "$lock/owner"
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
next=$(reserved_track)
if [ -n "$next" ] && [ "$next" != motion ]; then
    exit 75
fi
if [ "$next" = motion ]; then
    sed -i 1d "$reservation"
    if [ ! -s "$reservation" ]; then rm -f "$reservation"; fi
fi
echo 'Acquired panel lock'
mkdir -p "$out"
{
    date
    uname -m
    cat /proc/loadavg
} >"$out/printer.txt"
for delay in 1 2 3 4 5 6 7 8; do
    if normal_app; then break; fi
    sleep 3
done
normal_app || { echo 'Expected the normal deployed app to be running' >&2; exit 1; }
reply=$(wget -q -T 4 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state')
printf '%s' "$reply" | grep -Eq '"state": *"(standby|complete|cancelled|error)"'

python fake_proxy.py >"$out/fake.out" 2>&1 </dev/null &
fake_pid=$!
ready=0
for delay in 1 2 3 4 5 6; do
    sleep 1
    kill -0 "$fake_pid" || break
    if wget -q -T 2 -O - http://127.0.0.1:7199/motion-ready 2>/dev/null | grep -q 'true'; then
        ready=1
        break
    fi
done
if [ "$ready" -ne 1 ]; then
    cat "$out/fake.out" >&2
    echo 'Motion fake Moonraker failed readiness' >&2
    exit 1
fi
stopped=1
(cd "$deployed" && sh app.sh stop) >"$out/stop.log" 2>&1 || true
if normal_app; then stopped=0; echo 'Deployed panel app did not stop' >&2; exit 1; fi

run_case() {
    build=$1 spec=$2 suffix=${3:-}
    phase=${spec%%:*}
    mode=${spec#*:}
    case "$mode" in
        default) args='' ;;
        fast) args=--fast ;;
        default-capture) args=--capture ;;
        fast-capture) args='--fast --capture' ;;
        *) exit 2 ;;
    esac
    dest="$out/$build-$phase-$mode$suffix"
    mkdir -p "$dest"
    rm -f fake.json fake-posts.log
    memory_ok
    echo "Running $build $phase $mode $suffix"
    MOTION_EVIDENCE_DIR="$dest" nice -n 10 python panel_probe.py "$build" "$phase" $args >"$dest/probe.out" 2>&1 </dev/null &
    probe_pid=$!
    printf '%s\n' "$probe_pid" > probe.pid
    code=0
    wait "$probe_pid" || code=$?
    probe_pid=
    if [ "$code" -ne 0 ]; then cat "$dest/probe.out" >&2; exit "$code"; fi
}

if [ "$variant" = paired ]; then
    for pair in 1 2; do
        run_case baseline ab:fast "-pair$pair"
        run_case candidate ab:fast "-pair$pair"
    done
    variant=candidate
fi
for spec do
    run_case "$variant" "$spec"
done
exit 0
