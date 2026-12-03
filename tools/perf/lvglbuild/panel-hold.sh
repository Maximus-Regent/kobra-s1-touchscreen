#!/bin/sh
# Runs remotely, with an existing reservation. The host downloads evidence after restoration.
set -eu

root=/useremain/tmp/lvglbuild
runtime=/tmp/lvglbuild
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
lock=/tmp/panel.lock
owner=${1:?missing reservation}
[ "$(pwd -P)" = "$root" ] && [ "$(cat "$lock/owner")" = "$owner" ]
app= fake= walk= monitor= restore=0
export KOBRA_FBCON_STATE="$runtime/fbcon"

app_pids() {
    ps | awk '/[p]ython(3([.][0-9]+)?)? main[.]py([[:space:]]|$)/ {print $1}'
}

normal_running() {
    set -- $(app_pids)
    [ "$#" -eq 1 ] && [ "$(readlink "/proc/$1/cwd")" = "$deployed" ] &&
        [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]
}

stock_paused() {
    [ "$(cat "/proc/$stock/comm" 2>/dev/null)" = K3SysUi ] &&
        [ "$(awk '$1=="State:" {print $2}' "/proc/$stock/status" 2>/dev/null)" = T ]
}

await_ready() {
    local deadline=$(( $(date +%s) + 20 ))
    until "$@"; do
        [ "$(date +%s)" -lt "$deadline" ] || return 1
        usleep 200000
    done
}

proxy_ready() {
    kill -0 "$fake" 2>/dev/null &&
        wget -q -T 1 -O - http://127.0.0.1:7199/bench-ready | grep -q '"lvglbuild": true'
}

home_ready() {
    kill -0 "$app" 2>/dev/null && [ "$(cat "$runtime/app.pid" 2>/dev/null)" = "$app" ] &&
        [ "$(cat home.ready 2>/dev/null)" = "$app" ]
}

stop_child() {
    if [ -n "$1" ]; then
        kill "$1" 2>/dev/null || true
        wait "$1" 2>/dev/null || true
    fi
}

cleanup() {
    result=$?
    trap '' HUP INT TERM
    trap - EXIT
    stop_child "$monitor"
    stop_child "$walk"
    stop_child "$app"
    stop_child "$fake"
    if [ -f "$KOBRA_FBCON_STATE" ]; then
        python -B -c 'from kms_restore import restore_console; restore_console()' > kms-restore.log 2>&1 || result=1
    fi
    if [ "$restore" -eq 1 ]; then
        if stock_paused; then
            if ! normal_running; then
                (cd "$deployed" && sh app.sh start) </dev/null > restore.log 2>&1 || true
                await_ready normal_running || true
            fi
        fi
        if stock_paused && normal_running; then
            printf 'Restored one deployed app and paused K3SysUi\n'
        else
            printf 'Restoration needs the lead\n' >&2
            printf 'BROKEN %s\n' "$owner" > "$lock/owner"
            exit 1
        fi
    fi
    printf 'Hold seconds: %s\n' "$(( $(date +%s) - ${owner##* } ))"
    [ "$(cat "$lock/owner")" != "$owner" ] || rm -rf "$lock"
    exit "$result"
}

trap cleanup EXIT
trap 'exit 130' HUP INT TERM
stock=$(ps | awk '/[K]3SysUi/ && $0 !~ /awk/ {print $1; exit}')
[ -n "$stock" ] && stock_paused && normal_running
state=$(wget -q -T 3 -O - 'http://127.0.0.1:7125/printer/objects/query?print_stats=state' |
    sed -n 's/.*"state": *"\([a-z]*\)".*/\1/p')
case "$state" in standby|complete|cancelled|error) ;; *) echo 'Printer is active or state is unknown'; exit 1 ;; esac
min=61440
mem_available() { awk '$1=="MemAvailable:" {print $2; exit}' /proc/meminfo; }
[ "$(mem_available)" -ge 71680 ]
ulimit -c 0

monitor_health() {
    while :; do
        mem=$(mem_available)
        printf '%s\t%s\n' "$(date +%s)" "$mem"
        if [ "${mem:-0}" -le "$min" ] || ! stock_paused ||
           [ "$(($(date +%s) - ${owner##* }))" -ge 420 ]; then
            printf 'Panel safety limit reached, MemAvailable %s KiB\n' "$mem" >&2
            kill -TERM "$$"
            return
        fi
        sleep 1
    done
}

monitor_health > health.tsv &
monitor=$!
restore=1
(cd "$deployed" && sh app.sh stop) > stop.log 2>&1
[ -z "$(app_pids)" ] || { echo 'Another main.py is still running'; exit 1; }
printf 'standby\n' > phase
nice -n 10 python -B tools/panel-fixture.py > fake.out 2>&1 </dev/null &
fake=$!
await_ready proxy_ready || { echo 'Fake Moonraker readiness timed out'; exit 1; }

unset KOBRA_DEMO KOBRA_TAB KOBRA_DEBUG KOBRA_LVGL_STOCK KOBRA_PERF
export KOBRA_MOONRAKER=http://127.0.0.1:7199 no_proxy=127.0.0.1 NO_PROXY=127.0.0.1
export TZ='EST5EDT,M3.2.0,M11.1.0' KOBRA_DIM_AFTER=1800
index=0
walk_failed=0
for mode in stock tuned tuned stock; do
    index=$((index + 1))
    arm=$index-$mode
    printf '\nArm %s\n' "$arm"
    [ "$(mem_available)" -ge 71680 ]
    printf 'standby\n' > phase
    rm -f observe observation home.ready "$runtime/app.pid" "$runtime/app.log" "$runtime/app.log.1"
    KOBRA_LVGL_TUNED=0
    [ "$mode" != tuned ] || KOBRA_LVGL_TUNED=1
    export KOBRA_LVGL_TUNED
    nice -n 10 python -B tools/panel-probe.py > "$arm.app.out" 2>&1 </dev/null &
    app=$!
    if ! await_ready home_ready; then
        echo "No confirmed Home KMS flip in $arm"
        cat "$arm.app.out"
        [ ! -f "$runtime/app.log" ] || cp "$runtime/app.log" "$arm.app.log"
        exit 1
    fi
    nice -n 10 python -B tools/panel-walk.py "$mode" > "$arm.walk.jsonl" 2> "$arm.walk.err" &
    walk=$!
    if ! wait "$walk"; then
        printf 'Navigation stopped early in %s. Preserving observations and running the next arm.\n' "$arm"
        walk_failed=1
    fi
    walk=
    kill -0 "$app"
    stop_child "$app"
    app=
    cp "$runtime/app.log" "$arm.app.log"
    if grep -Eq 'Traceback| ERROR |Exception ignored' "$arm.app.out" "$arm.app.log"; then
        echo "App error in $arm"; exit 1
    fi
done
[ ! -s fake-posts.log ]
stop_child "$fake"
fake=
[ "$(mem_available)" -ge 71680 ]
stock_lib=/useremain/rinkhals/.current/opt/rinkhals/ui/lvgl
image=fixtures/gcodes/plate-00-256.png
LD_LIBRARY_PATH="$stock_lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
    busybox timeout -t 20 nice -n 10 tools/check-png "$image" 64 8 > png-stock.log
LD_LIBRARY_PATH="$root/artifacts/tuned${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
    busybox timeout -t 20 nice -n 10 tools/check-png "$image" 64 8 > png-tuned.log
grep -q '"attempts":8,"opened":0' png-stock.log
grep -q '"attempts":8,"opened":8,"cached":0,"uncached":8' png-tuned.log
exit "$walk_failed"
