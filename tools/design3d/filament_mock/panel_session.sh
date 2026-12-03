#!/bin/sh
# Runs on the printer. Wait for the FIFO turn, then own stop, test and restore.
set -eu
track=ace-filament
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
app=/useremain/tmp/design3d/ace-filament
temp=/tmp/design3d
queue=/tmp/panel.next
lock=/tmp/panel.lock
read_first() { head -n 1 "$queue" 2>/dev/null || true; }

results="$app/results"
case "${1:-session}" in
    enqueue)
        if ! grep -q "^$track " "$queue" 2>/dev/null; then
            printf '%s %s\n' "$track" "$(date +%s)" >> "$queue"
        fi
        cat "$queue"
        exit 0
        ;;
    session) ;;
    *) exit 2 ;;
esac

last=$(cat "$temp/ace-filament.released" 2>/dev/null || echo 0)
now=$(date +%s)
[ "$((now - last))" -ge 180 ] || { echo 'Three-minute panel cooldown is active'; exit 75; }
next=$(read_first)
case "$next" in
    ''|"$track "*) ;;
    *) echo "Ahead in panel queue: $next"; exit 75 ;;
esac
if ! mkdir "$lock" 2>/dev/null; then
    cat "$lock/owner" 2>/dev/null || true
    exit 75
fi
owner="$track $now"
printf '%s\n' "$owner" > "$lock/owner"
if [ -n "$next" ] && [ "$(read_first)" = "$next" ]; then
    sed -i '1d' "$queue"
    [ -s "$queue" ] || rm -f "$queue"
fi
echo "Acquired $owner"

restore=0
driver=
stock_pid=$(ps | awk '$5 ~ /(^|\/)K3SysUi$/ { print $1; exit }')
stock_alive() {
    [ -n "$stock_pid" ] && [ "$(cat "/proc/$stock_pid/comm" 2>/dev/null || true)" = K3SysUi ]
}
one_deployed() {
    set -- $(ps | awk '/python main[.]py$/ {print $1}')
    [ "$#" -eq 1 ] && [ "$(readlink "/proc/$1/cwd" 2>/dev/null)" = "$deployed" ] &&
        [ "$(tr '\000' ' ' < "/proc/$1/cmdline" 2>/dev/null)" = 'python main.py ' ] &&
        echo "Verified one deployed python main.py, PID $1, cwd $deployed"
}
cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    if [ -n "$driver" ]; then
        kill "$driver" 2>/dev/null || true
        wait "$driver" 2>/dev/null || true
    fi
    if [ "$restore" -eq 1 ]; then
        if [ -f "$temp/app.log" ]; then cp "$temp/app.log" "$results/app.log" || rc=1; fi
        rm -f "$temp/app.pid" "$temp/app.log" "$temp/app.log.1"
        if ! stock_alive; then
            echo 'K3SysUi is missing. Stopping without restarting or releasing the lock.' >&2
            exit 1
        fi
        if ! one_deployed; then
            if ps | awk '/python main[.]py$/ {found=1} END {exit !found}'; then
                echo 'An unexpected python main.py is still running. The lock remains for recovery.' >&2
                exit 1
            fi
            (cd "$deployed" && sh app.sh start) || rc=1
            sleep 15
            if ! one_deployed; then
                echo 'Failed to verify the production app. The lock remains for recovery.' >&2
                exit 1
            fi
        fi
        awk '/^MemAvailable:/ { print "MemAvailable after restore: " $2 " KiB" }' /proc/meminfo
    fi
    if [ "$(cat "$lock/owner" 2>/dev/null)" = "$owner" ]; then
        mkdir -p "$temp"
        date +%s > "$temp/ace-filament.released"
        rm -rf "$lock"
        echo "Released $track after $(($(date +%s) - now)) seconds"
    fi
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

memory_check() {
    available=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
    [ "${available:-0}" -gt 61440 ] && stock_alive
}

memory_check || { echo 'Panel memory or K3SysUi preflight failed'; exit 1; }
awk '/^MemAvailable:/ { print "MemAvailable before test: " $2 " KiB" }' /proc/meminfo
one_deployed || { echo 'The normal app is not the only python main.py'; exit 1; }
job=$(wget -q -T 5 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats' |
    python -c 'import json,sys; print(json.load(sys.stdin)["result"]["status"]["print_stats"]["state"])')
case "$job" in standby|complete|cancelled|error) ;; *) echo "Physical job state: $job"; exit 1 ;; esac
[ -r "$app/panel_drive.py" ]
mkdir -p "$temp" "$results"
ln -sfn "$deployed/fonts" "$app/fonts"
export KOBRA_MOONRAKER=http://127.0.0.1:7199 NO_PROXY=127.0.0.1 no_proxy=127.0.0.1
export PYTHONPATH=/useremain/rinkhals/.current/opt/rinkhals/ui PYTHONDONTWRITEBYTECODE=1
export KOBRA_PID_PATH="$temp/app.pid" KOBRA_LOG_PATH="$temp/app.log" KOBRA_DIM_AFTER=900
export KOBRA_CAPTURE_DIR="$results" KOBRA_CACHE="$results/cache" KOBRA_CJK_FONT=/ac_lib/lib/qt/fonts/NotoSansHans-Medium.otf
export TZ='EST5EDT,M3.2.0,M11.1.0' STOCK_UI_PID="$stock_pid"
restore=1
(cd "$deployed" && sh app.sh stop)
sleep 1
if ps | awk '/python main[.]py$/ {found=1} END {exit !found}'; then
    echo 'A python main.py process survived app.sh stop' >&2
    exit 1
fi
cd "$app"
python panel_drive.py &
driver=$!
while kill -0 "$driver" 2>/dev/null; do
    if ! memory_check || [ "$(( $(date +%s) - now ))" -ge 420 ]; then
        echo 'Panel memory, stock UI or session deadline guard stopped the run' >&2
        exit 1
    fi
    sleep 1
done
result=0
wait "$driver" || result=$?
driver=
exit "$result"
