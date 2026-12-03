#!/bin/sh
set -eu
ulimit -c 0
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
stock=$(ps | awk '/[K]3SysUi/ { print $1; exit }')
lock=/tmp/panel.lock
owner=${2:?Expected the owner of the acquired panel lease}
watcher= restore=no
plan=${1:-full}
camera=

capture() {
    dmesg >"kernel-$1.log"
    cat /proc/interrupts >"interrupts-$1.log"
}

cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    [ -z "$watcher" ] || { kill "$watcher" 2>/dev/null || true; wait "$watcher" 2>/dev/null || true; }
    capture after || true
    if [ "$restore" = yes ]; then
        if python panel_state.py stopped "$stock" >>restore.log 2>&1; then
            (cd "$deployed" && sh app.sh start) </dev/null >>restore.log 2>&1 || true
        fi
        count=0
        while ! python panel_state.py normal "$stock" >normal.log 2>&1; do
            count=$((count + 1))
            if [ "$count" -ge 35 ]; then
                cat normal.log
                echo 'STOP: deployed app restoration unverified'
                rc=1
                break
            fi
            sleep 1
        done
        cat normal.log
    fi
    if [ -n "$owner" ] && [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        rm -rf "$lock"
        echo 'Released panel lock'
    fi
    exit "$rc"
}

idle() {
    python - <<'PY'
import json
from urllib.request import ProxyHandler, build_opener
url = 'http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state'
with build_opener(ProxyHandler({})).open(url, timeout=4) as r:
    status = json.load(r)['result']['status']
if status['print_stats']['state'] not in ('standby', 'complete') or status['webhooks']['state'] != 'ready':
    raise SystemExit(f'Printer is not ready and idle: {status}')
PY
}

check_kernel() {
    capture after
    python - <<'PY'
from pathlib import Path
import re
before = set(Path('kernel-before.log').read_text(errors='replace').splitlines())
after = Path('kernel-after.log').read_text(errors='replace').splitlines()
bad = re.compile(r'rga.*(?:err|fail|timeout)|(?:drm|vop).*?(?:err|fail|timeout)|'
                 r'iommu.*fault|Oops|Call trace|out of memory|watchdog|BUG:', re.I)
errors = [line for line in after if line not in before and bad.search(line)]
if errors:
    raise SystemExit('STOP: new kernel errors\n' + '\n'.join(errors))
PY
}

memory() { awk '/^MemAvailable:/ { print $2; exit }' /proc/meminfo; }
uptime_s() { awk '{ print int($1) }' /proc/uptime; }
rga_irq() { awk '/rga2/ { print $2; found=1; exit } END { if (!found) exit 1 }' "$1"; }

monitor() {
    while :; do
        available=$(memory)
        printf '%s %s\n' "$(uptime_s)" "$available"
        if [ "$available" -le 61440 ] || [ ! -r "/proc/$stock/stat" ] ||
           [ "$(awk '{print $3}' "/proc/$stock/stat")" != T ] || [ "$(uptime_s)" -ge "$deadline" ]; then
            echo 'STOP: memory, stock-process or session time limit' >&2
            kill -TERM "$$"
            return
        fi
        if [ -n "$camera" ] && [ "$(cat "/proc/$camera/comm" 2>/dev/null || true)" != mjpg_streamer ]; then
            echo 'STOP: camera process stopped during the comparison' >&2
            kill -TERM "$$"
            return
        fi
        sleep 1
    done
}

[ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ] || { echo 'STOP: panel lease is missing'; exit 1; }
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
if [ -z "$stock" ]; then
    echo 'STOP: K3SysUi is missing; notify the lead'
    exit 1
fi
[ "$(memory)" -gt 61440 ] || { echo 'STOP: under the 60 MiB panel floor'; exit 1; }
python panel_state.py normal "$stock"
idle
deadline=$(( $(uptime_s) + 405 ))
capture before
oops=$(grep -ci oops kernel-before.log || true)
echo "Preflight dmesg oops count $oops"
[ "$oops" = 0 ] || { echo 'STOP: kernel has oopses'; exit 1; }
irq_before=$(rga_irq interrupts-before.log)
echo "Initial rga2 IRQ count $irq_before"
if [ "$plan" = slide-blend ] || [ "$plan" = profile ]; then
    camera=$(ps | awk '/[m]jpg_streamer/ { print $1; exit }')
    [ -n "$camera" ] && [ "$(cat "/proc/$camera/comm")" = mjpg_streamer ] || { echo 'STOP: camera is not running'; exit 1; }
    echo "Camera process retained, PID $camera"
    [ -f neon_control.so ] || { echo 'STOP: paired NEON control missing'; exit 1; }
fi
grep -E '^MemAvailable:|^Cma' /proc/meminfo >cma-resident.log
if [ -r /proc/rk_dma_heap/alloc_bitmap ]; then cat /proc/rk_dma_heap/alloc_bitmap >>cma-resident.log; fi
restore=yes
(cd "$deployed" && sh app.sh stop) </dev/null >stop.log 2>&1 || true
python panel_state.py stopped "$stock"
monitor >memory.log & watcher=$!

run_case() {
    priority=$1
    shift
    [ "$(uptime_s)" -lt "$((deadline - 20))" ] || { echo 'STOP: no time for another case'; exit 1; }
    idle
    check_kernel
    echo "Running at nice $priority: $*"
    rc=0
    timeout -t 16 -s KILL nice -n "$priority" python demo.py "$@" || rc=$?
    check_kernel
    [ "$rc" = 0 ] || { echo "STOP: demo $* returned $rc"; exit "$rc"; }
}

run_demo() { run_case 10 "$@"; }

run_demo rga copy
irq_probe=$(rga_irq interrupts-after.log)
cp interrupts-after.log interrupts-copy-probe.log
echo "Copy probe rga2 IRQ count $irq_before -> $irq_probe"
[ "$irq_probe" -gt "$irq_before" ] || { echo 'STOP: copy probe produced no RGA completion IRQ'; exit 1; }

if [ "$plan" = profile ]; then
    : >priority.log
    for width in 800 696; do
        for first in 1 2 3 4 5; do
            if [ $((first % 2)) = 0 ]; then order='0 10'; else order='10 0'; fi
            for candidate_nice in $order; do
                run_case "$candidate_nice" rga batch slide "$width" "$first" 1 -1 priority >>priority.log 2>&1
            done
        done
    done
    cat priority.log
    winner=$(python - <<'PY'
import json
from pathlib import Path
buckets = {0: [], 10: []}
for line in Path('priority.log').read_text().splitlines():
    if line.startswith('{'):
        row = json.loads(line)
        if row.get('event') == 'transition':
            buckets[row['nice']].append(len(row['missed_vblanks']))
if any(len(values) != 10 for values in buckets.values()):
    raise SystemExit('Priority diagnostics are incomplete')
print(0 if sum(buckets[0]) < sum(buckets[10]) else 10)
PY
    )
    echo "Priority selected for paired runs: nice $winner"

    for width in 800 696; do
        for first in 1 6 11 16; do
            if [ "$first" = 6 ] || [ "$first" = 16 ]; then order='neon rga'; else order='rga neon'; fi
            for engine in $order; do
                run_case "$winner" "$engine" batch slide "$width" "$first" 5 -1 paired
            done
        done
    done
    for width in 800 696; do
        for first in 1 6 11 16; do run_case "$winner" neon batch fade "$width" "$first" 5 -1 paired; done
    done
    chosen=-1
    for variant in 0 1 2; do
        run_case "$winner" rga blend-variant "$variant" >"blend-variant-$variant.log" 2>&1
        cat "blend-variant-$variant.log"
        if [ "$chosen" = -1 ] && grep -q '"outcome": "pass"' "blend-variant-$variant.log"; then chosen=$variant; fi
    done
    if [ "$chosen" != -1 ]; then
        for width in 800 696; do
            run_case "$winner" rga validate-blend "$chosen" "$width" >"blend-check-$width.log" 2>&1
            cat "blend-check-$width.log"
            if grep -q '"outcome": "pass"' "blend-check-$width.log"; then
                for first in 1 6 11 16; do run_case "$winner" rga batch fade "$width" "$first" 5 "$chosen" paired; done
            fi
        done
    fi
    echo 'Panel retest complete'
    exit 0
fi

if [ "$plan" = slide-blend ]; then
    paired() {
        effect=$1
        width=$2
        candidate=$3
        for first in 1 6 11 16; do
            if [ "$first" = 6 ] || [ "$first" = 16 ]; then
                order='neon rga'
            else
                order='rga neon'
            fi
            for engine in $order; do
                if [ "$engine" = rga ] && [ "$effect" = fade ] && [ "$candidate" = -1 ]; then continue; fi
                run_demo "$engine" batch "$effect" "$width" "$first" 5 "$candidate"
            done
        done
    }

    for width in 800 696; do paired slide "$width" -1; done
    chosen=-1
    for variant in 0 1 2; do
        run_demo rga blend-variant "$variant" >"blend-variant-$variant.log" 2>&1
        cat "blend-variant-$variant.log"
        if [ "$chosen" = -1 ] && grep -q '"outcome": "pass"' "blend-variant-$variant.log"; then chosen=$variant; fi
    done
    for width in 800 696; do
        validated=-1
        if [ "$chosen" != -1 ]; then
            run_demo rga validate-blend "$chosen" "$width" >"blend-check-$width.log" 2>&1
            cat "blend-check-$width.log"
            if grep -q '"outcome": "pass"' "blend-check-$width.log"; then validated=$chosen; fi
        fi
        paired fade "$width" "$validated"
    done
    echo 'Panel retest complete'
    exit 0
fi

run_demo rga jobs 800
run_demo rga jobs 696
for run in 1 2 3; do
    if [ "$run" = 2 ]; then direction=-1; scene=reverse; else direction=1; scene=forward; fi
    for width in 800 696; do
        for effect in slide fade; do
            if [ "$run" = 2 ] && [ -f neon_control.so ]; then
                run_demo neon "$effect" "$width" "$direction" "$scene" "$run"
            fi
            run_demo rga "$effect" "$width" "$direction" "$scene" "$run"
            if [ "$run" != 2 ] && [ -f neon_control.so ]; then
                run_demo neon "$effect" "$width" "$direction" "$scene" "$run"
            fi
        done
    done
done
echo 'Panel retest complete'
