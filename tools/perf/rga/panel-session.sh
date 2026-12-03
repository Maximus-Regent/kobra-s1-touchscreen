#!/bin/sh
set -eu
track=/tmp/rga
flash=/useremain/tmp/rga
app=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
queue=/tmp/panel.next
cd "$flash"
ulimit -c 0
export PYTHONDONTWRITEBYTECODE=1

all_main_pids() {
    ps | awk '/[p]ython(3([.][0-9]+)?)? main[.]py([[:space:]]|$)/ {print $1}'
}

check_app() {
    restored_pid=$(all_main_pids)
    [ -n "$restored_pid" ] &&
        [ "$restored_pid" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ] &&
        [ "$(readlink "/proc/$restored_pid/cwd")" = "$app" ]
}

check_stock_ui() {
    KOBRA_STOCK_UI_PID=$(ps | awk '/[K]3SysUi/ {print $1; exit}')
    [ -n "$KOBRA_STOCK_UI_PID" ] &&
        [ "$(cat "/proc/$KOBRA_STOCK_UI_PID/comm" 2>/dev/null)" = K3SysUi ]
}

restore() {
    status=$?
    trap - EXIT
    trap '' HUP INT TERM
    if [ "$stopped" = yes ]; then
        if ! check_stock_ui; then
            echo 'K3SysUi disappeared. Stop and notify the lead. The panel lock remains held.' >&2
            exit 1
        fi
        (cd "$app" && sh app.sh start) >"$flash/restore.log" 2>&1 || true
        attempts=0
        until check_app; do
            attempts=$((attempts + 1))
            if [ "$attempts" -ge 30 ]; then
                echo 'Deployed app did not restore. The panel lock remains held.' >&2
                exit 1
            fi
            sleep 1
        done
        first_pid=$restored_pid
        sleep 3
        if ! check_app || [ "$restored_pid" != "$first_pid" ]; then
            echo 'Deployed app did not stay running. The panel lock remains held.' >&2
            exit 1
        fi
        echo "Restored exactly one deployed python main.py, PID $restored_pid, cwd $app"
    fi
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        python -c 'from pathlib import Path; p=Path("/tmp/panel.lock"); (p/"owner").unlink(); p.rmdir()'
        echo 'Released panel lock'
    fi
    exit "$status"
}

kernel_lines() {
    dmesg | grep -Ei 'rga|iommu|oops|call trace|watchdog|BUG:|unable to handle|out of memory' || true
}

check_kernel() {
    kernel_lines >"$flash/dmesg-after.txt"
    python - <<'PY'
from pathlib import Path
import re

before = set(Path("dmesg-before.txt").read_text(errors="replace").splitlines())
after = [row for row in Path("dmesg-after.txt").read_text(errors="replace").splitlines()
         if row not in before]
bad = re.compile(r"\b(?:oops|call trace|watchdog|unable to handle|out of memory)\b|\bBUG:"
                 r"|rga.*(?:error|fail|timeout)|iommu.*fault", re.I)
if any(bad.search(row) for row in after):
    raise SystemExit("Kernel reported an error after the RGA test:\n" + "\n".join(after))
PY
}

[ -s "$queue" ] || exit 75
read -r queued ts <"$queue"
[ "$queued" = rga ] && [ ! -d "$lock" ] || exit 75
check_stock_ui || { echo 'K3SysUi is missing. Panel left untouched.'; exit 1; }
export KOBRA_STOCK_UI_PID
available=$(awk '/^MemAvailable:/ {print $2; exit}' /proc/meminfo)
[ "$available" -ge 61440 ] || { echo "MemAvailable is $available KiB. Panel left untouched."; exit 1; }
check_app || {
    # A preceding panel holder can be restoring the supervisor and application.
    echo 'Waiting for one confirmed deployed application'
    exit 75
}
stopped=no
started=$(date +%s)
owner=$(python panel_queue.py acquire rga) || exit $?
trap restore EXIT
trap 'exit 130' HUP INT TERM

python - <<'PY'
import json
from urllib.request import ProxyHandler, build_opener

url = "http://127.0.0.1:7125/printer/objects/query?print_stats=state&webhooks=state"
with build_opener(ProxyHandler({})).open(url, timeout=4) as response:
    status = json.load(response)["result"]["status"]
state = status["print_stats"]["state"]
if state not in {"standby", "complete"} or status["webhooks"]["state"] != "ready":
    raise SystemExit("Panel left untouched. Printer state is " + state)
print("Moonraker confirmed idle state " + state)
PY
kernel_lines >"$flash/dmesg-before.txt"
grep -i rga /proc/interrupts >"$flash/irq-before.txt"
echo "Stopped-path PID before session $restored_pid, available memory $available KiB"
stopped=yes
(cd "$app" && sh app.sh stop) >"$flash/stop.log" 2>&1 || true
if [ -n "$(all_main_pids)" ]; then
    stopped=no
    echo 'A main.py process survived app.sh stop. Stop and notify the lead.'
    exit 1
fi

run_case() {
    [ "$(( $(date +%s) - started ))" -le 510 ] || {
        echo 'Ending test to leave time to restore the app'
        exit 1
    }
    status=0
    timeout -t 22 -s KILL nice -n 10 python kms_panel.py "$@" || status=$?
    grep -i rga /proc/interrupts >"$flash/irq-after.txt"
    check_kernel
    if [ "$status" -ne 0 ]; then
        echo "Case $* stopped the run (status $status)"
        exit "$status"
    fi
}

run_case probe
check_rgb() {
    python - "$1" <<'PY'
import json
from pathlib import Path
import sys

rows = [json.loads(line) for line in Path("session.log").read_text().splitlines()
        if line.startswith("{")]
case = sys.argv[1]
reference = next(r["rgb_sha256"] for r in rows if r.get("case") == case and r["mode"] == "cpu")
if rows[-1]["rgb_sha256"] != reference:
    raise SystemExit(f"RGA scanout RGB diverged from the software KMS path on {case}; stopping")
PY
}

for case in full small tiny; do
    for mode in cpu rga rga cpu cpu rga; do
        run_case "$mode" "$case"
        if [ "$mode" = rga ]; then check_rgb "$case"; fi
    done
done
grep -i rga /proc/interrupts >"$flash/irq-after.txt"
echo 'Panel run complete'
