#!/bin/sh
set -eu
cd /useremain/tmp/fx60-rga
ulimit -c 0
export PYTHONDONTWRITEBYTECODE=1
runtime=/tmp/fx60-rga
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
stock=$(ps | awk '/[K]3SysUi/ { print $1; exit }')
owner=
app_pid=
fake_pid=
watch_pid=
stopped=no

stop_child() {
    [ -n "$1" ] || return 0
    kill -TERM "$1" 2>/dev/null || true
    n=0
    while kill -0 "$1" 2>/dev/null && [ "$n" -lt 3 ]; do
        sleep 1
        n=$((n + 1))
    done
    kill -KILL "$1" 2>/dev/null || true
    wait "$1" 2>/dev/null || true
}

check_stock() {
    [ -n "$stock" ] && [ "$(cat "/proc/$stock/comm" 2>/dev/null)" = K3SysUi ] &&
        [ "$(awk '{print $3}' "/proc/$stock/stat")" = T ]
}

restore_normal() {
    check_stock || return 1
    if ! python panel_state.py normal "$stock" >normal.log 2>&1; then
        python panel_state.py stopped "$stock" >&2 || return 1
        (cd "$deployed" && sh app.sh start) </dev/null >restore.log 2>&1 || true
    fi
    n=0
    until python panel_state.py normal "$stock" >normal.log 2>&1; do
        check_stock || return 1
        [ "$n" -lt 35 ] || return 1
        sleep 1
        n=$((n + 1))
    done
    sleep 2
    python panel_state.py normal "$stock" | tee normal.log
}

cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    set +e
    stop_child "$watch_pid"
    stop_child "$app_pid"
    stop_child "$fake_pid"
    if [ "$stopped" = yes ] && ! restore_normal; then
        echo 'STOP: deployment restoration failed; retain lock and notify lead' >&2
        exit 1
    fi
    if [ -n "$owner" ] && [ "$(cat /tmp/panel.lock/owner 2>/dev/null)" = "$owner" ]; then
        if python - "$owner" <<'PY'
from pathlib import Path
import sys
lock = Path('/tmp/panel.lock')
owner_file = lock / 'owner'
owner = owner_file.read_text()
if owner.strip() != sys.argv[1]:
    raise SystemExit('Panel lock owner changed')
owner_file.unlink()
try:
    lock.rmdir()
except OSError:
    owner_file.write_text(owner)
    raise
PY
        then
            echo 'Released panel lock'
        else
            echo 'STOP: panel lock release failed' >&2
            exit 1
        fi
    fi
    exit "$rc"
}

idle() {
    python - <<'PY'
import json
from urllib.request import ProxyHandler, build_opener
url = 'http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state'
with build_opener(ProxyHandler({})).open(url, timeout=4) as response:
    status = json.load(response)['result']['status']
assert status['print_stats']['state'] in ('standby', 'complete'), status
assert status['webhooks']['state'] == 'ready', status
PY
}

memory() { awk '/^MemAvailable:/ { print $2; exit }' /proc/meminfo; }

check_kernel() {
    dmesg >kernel-after.log
    python - <<'PY'
from pathlib import Path
import re
before = set(Path('kernel-before.log').read_text(errors='replace').splitlines())
bad = re.compile(r'rga.*(?:err|fail|timeout)|(?:drm|vop).*?(?:err|fail|timeout)|'
                 r'iommu.*fault|Oops|Call trace|out of memory|watchdog|BUG:', re.I)
errors = [row for row in Path('kernel-after.log').read_text(errors='replace').splitlines()
          if row not in before and bad.search(row)]
if errors:
    raise SystemExit('New kernel errors. Stop and notify the lead.\n' + '\n'.join(errors))
PY
}

health() {
    while :; do
        available=$(memory)
        printf '%s %s\n' "$(date +%s)" "$available"
        if ! check_stock || [ "$available" -le 61440 ]; then
            echo 'STOP: paused stock UI or memory check failed' >&2
            kill -TERM "$$"
            return
        fi
        sleep 1
    done
}

python panel_queue.py peek fx60-rga || exit $?
check_stock || { echo 'STOP: paused K3SysUi is missing'; exit 1; }
[ "$(memory)" -gt 61440 ] || { echo 'STOP: less than the 60 MiB panel floor'; exit 1; }
python panel_state.py normal "$stock" || { [ ! -d /tmp/panel.lock ] || exit 75; exit 1; }
idle
owner=$(python panel_queue.py acquire fx60-rga) || exit $?
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
dmesg >kernel-before.log
grep -i rga /proc/interrupts >irq-before.log
stopped=yes
(cd "$deployed" && sh app.sh stop) </dev/null >stop.log 2>&1 || true
python panel_state.py stopped "$stock"
health >memory.log & watch_pid=$!

run_demo() {
    idle
    check_kernel
    rc=0
    timeout -t 12 -s KILL nice -n 10 python demo.py "$@" || rc=$?
    grep -i rga /proc/interrupts >irq-after.log
    check_kernel
    [ "$rc" -eq 0 ] || { echo "STOP: demo $* returned $rc"; exit "$rc"; }
}

run_demo copy
for width in 800 696; do
    run_demo slide "$width" 1 forward
    run_demo slide "$width" -1 reverse
done
run_demo blend
for width in 800 696; do
    run_demo fade "$width" 1 forward
    run_demo fade "$width" -1 reverse
done

nice -n 10 python fakemoon.py >fake.log 2>&1 & fake_pid=$!
sleep 1
kill -0 "$fake_pid"
wget -qO- http://127.0.0.1:7199/bench-ready
echo
for mode in cut slide fade fade slide cut; do
    idle
    check_kernel
    run=${run:-0}; run=$((run + 1))
    rm -f "$runtime/app.pid" "$runtime/app.log" "$runtime/app.log.1"
    export KOBRA_MOONRAKER=http://127.0.0.1:7199 KOBRA_TRANSITION_TRACE=1 KOBRA_TAB=home
    export TZ='EST5EDT,M3.2.0,M11.1.0'
    if [ "$mode" = cut ]; then unset KOBRA_TRANSITION; else export KOBRA_TRANSITION=$mode; fi
    log="app-$run-$mode.log"
    nice -n 10 python main.py >"$log" 2>&1 & app_pid=$!
    n=0
    until [ -s "$runtime/app.pid" ] && grep -q '"event": "paint"' "$log"; do
        kill -0 "$app_pid"
        [ "$n" -lt 12 ] || { echo "STOP: app $mode did not start"; exit 1; }
        sleep 1
        n=$((n + 1))
    done
    rc=0
    timeout -t 25 -s KILL nice -n 10 python trial_input.py "$mode" "$log" "$stock" "$app_pid" >"input-$run-$mode.log" 2>&1 || rc=$?
    stop_child "$app_pid"
    app_pid=
    check_kernel
    [ ! -s fake-posts.log ] || { echo 'STOP: fake proxy received a command'; exit 1; }
    if [ -f "$runtime/app.log" ]; then cp "$runtime/app.log" "detail-$run-$mode.log"; fi
    [ "$rc" -eq 0 ] || { cat "input-$run-$mode.log"; exit "$rc"; }
done
grep -i rga /proc/interrupts >irq-after.log
echo 'Panel run complete'
