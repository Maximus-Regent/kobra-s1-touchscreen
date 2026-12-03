#!/bin/sh
# Printer-side runner. The session starts and ends with a verified deployed app.
set -eu
root=/useremain/tmp/fx60-neon
tools=$root/app/tools
runtime=/tmp/fx60-neon
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
mode=$1
results=$root/results/$2
owner=
app=
fake=
health=
restore=0
stock=

memory() { awk '$1 == "MemAvailable:" { print $2; exit }' /proc/meminfo; }

state() { python -B "$tools/panel_state.py" "$1" "$stock"; }

stats() {
    for comm in /proc/[0-9]*/comm; do
        if read -r name 2>/dev/null < "$comm"; then
            case "$name" in
                gklib|mjpg_streamer)
                    awk '{print $2, $1, "cpu_ticks", $14 + $15, "nice", $19, "policy", $41}' "${comm%/comm}/stat"
                    ;;
            esac
        fi
    done
    awk 'NR == 1 {print; exit}' /proc/stat
}

stock_ok() {
    read -r name < "/proc/$stock/comm" && [ "$name" = K3SysUi ] &&
        read -r pid comm status rest < "/proc/$stock/stat" && [ "$status" = T ]
}

stop() {
    if [ -n "$1" ]; then
        kill "$1" 2>/dev/null || :
        n=0
        while kill -0 "$1" 2>/dev/null && [ "$n" -lt 3 ]; do
            n=$((n + 1))
            sleep 1
        done
        if [ "$n" -eq 3 ]; then kill -KILL "$1" 2>/dev/null || :; fi
        wait "$1" 2>/dev/null || :
    fi
}

cleanup() {
    rc=$?
    trap - EXIT HUP INT TERM
    set +e
    stop "$health"
    stop "$app"
    stop "$fake"
    rm -f "$runtime/app.ready"
    if [ -f "$results/dmesg.before" ]; then check_kernel || rc=1; fi
    if [ "$restore" = 1 ]; then
        if ! stock_ok; then
            echo 'STOP: unexpected stock UI or panel state. Tell the lead.'
            exit 1
        fi
        if ! state normal > "$results/restore.log" 2>&1; then
            if ! state stopped; then
                echo 'STOP: another process still owns the panel. Tell the lead.'
                exit 1
            fi
            (cd "$deployed" && sh app.sh start)
            n=0
            while ! state normal > "$results/restore.log" 2>&1; do
                n=$((n + 1))
                if [ "$n" -ge 30 ]; then
                    echo 'STOP: deployed app did not restore. Tell the lead.'
                    exit 1
                fi
                sleep 1
            done
        fi
        cat "$results/restore.log"
    fi
    if [ -n "$owner" ] && [ "$(cat /tmp/panel.lock/owner)" = "$owner" ]; then
        python -B -c 'from pathlib import Path; p=Path("/tmp/panel.lock"); (p/"owner").unlink(); p.rmdir()'
    fi
    exit "$rc"
}

check_kernel() {
    dmesg > "$results/dmesg.after"
    python -B - "$results" <<'PY'
from pathlib import Path
import re
import sys
root = Path(sys.argv[1])
before = set((root / 'dmesg.before').read_text(errors='replace').splitlines())
new = [line for line in (root / 'dmesg.after').read_text(errors='replace').splitlines() if line not in before]
relevant = [line for line in new if re.search(r'drm|vop|fb0|hung task|oops|out of memory', line, re.I)]
(root / 'kernel.log').write_text('\n'.join(relevant) + '\n')
if any(re.search(r'error|hang|oops|timeout|fail|out of memory', line, re.I) for line in relevant):
    raise SystemExit('STOP: new display-related kernel error or OOM. Tell the lead.')
PY
}

run_demo() {
    cd "$root/demo"
    stats > "$results/demo.cpu.before"
    timeout -t 50 nice -n 10 python -B demo.py > "$results/demo.jsonl" 2> "$results/demo.err" &
    app=$!
    wait "$app"
    app=
    stats > "$results/demo.cpu.after"
    check_kernel
}

run_arm() {
    arm=$1
    source=$2
    effect=$3
    dirty=${4:-1}
    cd "$root/app/$source"
    rm -f "$runtime/app.ready" "$runtime/app.pid" "$runtime/app.log" "$runtime/app.log.1"
    ln -sfn "$deployed/fonts" fonts
    KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_FX60="$effect" KOBRA_FX60_TRACE=1 KOBRA_FX60_FIXTURE=1 \
        KOBRA_FX60_DIRTY_ROWS="$dirty" \
        TZ='EST5EDT,M3.2.0,M11.1.0' nice -n 10 python -B panel_app.py \
        > "$results/$arm.jsonl" 2> "$results/$arm.err" &
    app=$!
    n=0
    while [ ! -f "$runtime/app.ready" ]; do
        kill -0 "$app"
        n=$((n + 1))
        [ "$n" -lt 16 ]
        sleep 1
    done
    sleep 3
    stats > "$results/$arm.cpu.before"
    rm -f "$results/response"
    printf '{"arm":"%s","stock":%s,"app":%s}\n' "$arm" "$stock" "$app" > "$results/request.tmp"
    mv "$results/request.tmp" "$results/request.json"
    n=0
    while [ ! -f "$results/response" ]; do
        kill -0 "$app" && kill -0 "$fake"
        n=$((n + 1))
        [ "$n" -lt 30 ]
        sleep 1
    done
    [ "$(cat "$results/response")" = ok ]
    stats > "$results/$arm.cpu.after"
    awk '$1 == "VmHWM:" || $1 == "VmRSS:"' "/proc/$app/status" > "$results/$arm.memory"
    stop "$app"
    app=
    cp "$runtime/app.log" "$results/$arm.app.log"
    check_kernel
}

mkdir -p "$results"
trap cleanup EXIT
trap 'exit 124' HUP INT TERM
owner=$(python -B "$tools/panel_queue.py" take fx60-neon)
echo "Acquired panel for $owner"
for comm in /proc/[0-9]*/comm; do
    if read -r name 2>/dev/null < "$comm" && [ "$name" = K3SysUi ]; then
        stock=${comm%/comm}
        stock=${stock##*/}
        break
    fi
done
[ -n "$stock" ] && stock_ok || { echo 'STOP: K3SysUi missing or resumed. Tell the lead.'; exit 1; }
state normal
python -B - <<'PY'
import json
import urllib.request
with urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats', timeout=4) as response:
    state = json.load(response)['result']['status']['print_stats']['state']
print('print state', state)
if state not in ('standby', 'complete'):
    raise SystemExit('printer must be idle')
PY
available=$(memory)
echo "MemAvailable before stop $available KiB"
[ "$available" -gt 61440 ]
dmesg > "$results/dmesg.before"
parent=$$
(
    while stock_ok; do
        available=$(memory)
        printf '%s %s\n' "$(date +%s)" "$available"
        [ "$available" -gt 61440 ] || break
        sleep 1
    done
    echo 'STOP: stock UI state changed or available memory reached 60 MiB.'
    kill -TERM "$parent"
) > "$results/health.log" &
health=$!
restore=1
(cd "$deployed" && sh app.sh stop) || :
n=0
while ! state stopped > "$results/stop.log" 2>&1; do
    n=$((n + 1))
    if [ "$n" -ge 5 ]; then cat "$results/stop.log"; exit 1; fi
    sleep 1
done
cat "$results/stop.log"

if [ "$mode" != app ]; then
    run_demo
fi
if [ "$mode" != demo ]; then
    cd "$results"
    nice -n 10 python -B "$tools/panel_host.py" > fake.log 2>&1 &
    fake=$!
    n=0
    until wget -q -T 1 -O - http://127.0.0.1:7199/bench-ready; do
        kill -0 "$fake"
        n=$((n + 1))
        [ "$n" -lt 8 ]
        sleep 1
    done
    run_arm A1 base ''
    run_arm B1 candidate slide
    run_arm C1 candidate fade
    run_arm C2 candidate fade 0
    run_arm B2 candidate slide
    run_arm A2 base ''
fi
check_kernel
rm -f "$results/dmesg.before" "$results/dmesg.after"
