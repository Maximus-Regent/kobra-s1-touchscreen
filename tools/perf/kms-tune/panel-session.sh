#!/bin/sh
# Runs on the printer after the local waiter acquired the FIFO lock and staged.
set -eu
R=/tmp/kms-tune
U=/useremain/tmp/kms-tune
E=$U/results
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
export KOBRA_MOONRAKER=http://127.0.0.1:7199
export KOBRA_FBCON_STATE=$R/fbcon KOBRA_DIM_AFTER=1800 KOBRA_LVGL_STOCK=1
export TZ='EST5EDT,M3.2.0,M11.1.0'
export KOBRA_FAKE_CONFIG=$R/fake.json KOBRA_FAKE_POST_LOG=$R/fake-posts.log
. "$U/app/kms-tunables.sh"
KMS_TUNABLE_STATE=$R/tunables
vm=/proc/sys/vm/compaction_proactiveness
vblank=/sys/module/drm/parameters/vblankoffdelay
usecs=/proc/sys/net/core/netdev_budget_usecs
packets=/proc/sys/net/core/netdev_budget

child= sampler= proxy= guard= stopped=0 saved=0
memory() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
stock() { ps | awk '$4 ~ /^T/ && $5 ~ /(^|\/)K3SysUi$/ {ok=1} END{exit !ok}'; }
camera() { ps | awk '$5 ~ /(^|\/)mjpg_streamer$/ {ok=1} END{exit !ok}'; }
normal() {
    for pid in $(ps | awk '$5 ~ /(^|\/)python(3)?$/ && $6 == "main.py" {print $1}'); do
        [ "$(readlink "/proc/$pid/cwd" 2>/dev/null)" != "$DEP" ] || printf '%s\n' "$pid"
    done
}
safe() {
    stock && camera && [ "$(memory)" -gt 61440 ] || { echo 'Stock, camera or memory guard failed'; return 1; }
    if dmesg | grep -qE 'Oops|Internal error'; then
        echo 'Kernel Oops found, stopping panel run'
        return 1
    fi
}
read_knobs() {
    local path value
    for path in "$vm" "$vblank" "$usecs" "$packets"; do
        value=$(cat "$path" 2>/dev/null) || value=unavailable
        printf '%s %s\n' "$path" "$value"
    done
}
stop_child() {
    [ -n "$child" ] || return 0
    kill -TERM "$child" 2>/dev/null || :
    for i in 1 2 3; do
        if ! kill -0 "$child" 2>/dev/null; then break; fi
        sleep 1
    done
    kill -KILL "$child" 2>/dev/null || :
    wait "$child" 2>/dev/null || :
    child=
}
restore_console() {
    PYTHONPATH="$U/app" python -B -c 'from kms_restore import restore_console; restore_console()'
    rm -f "$R/fbcon"
}
cleanup() {
    rc=$?
    trap - EXIT
    trap '' INT TERM HUP
    [ -z "$guard" ] || kill -TERM "$guard" 2>/dev/null || :
    if [ -n "$sampler" ]; then
        kill -TERM "$sampler" 2>/dev/null || :
        wait "$sampler" 2>/dev/null || :
    fi
    stop_child
    [ -z "$proxy" ] || kill -TERM "$proxy" 2>/dev/null || :
    [ ! -f "$R/app.log" ] || cp "$R/app.log" "$E/last.app.log"
    knobs_ok=1
    if [ "$saved" = 1 ]; then
        kms_tunables restore || knobs_ok=0
        read_knobs >"$E/tunables.after"
        cmp -s "$E/tunables.before" "$E/tunables.after" || knobs_ok=0
        cat "$E/tunables.after"
    fi
    if [ "$stopped" = 1 ]; then
        echo RESTORING
        restore_console || rc=1
        if ! stock; then echo 'K3SysUi missing or no longer paused. Lock retained for the lead.'; exit 1; fi
        (cd "$DEP" && sh app.sh start) || rc=1
        restored=0
        for i in $(seq 1 38); do
            set -- $(normal)
            if [ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]; then
                echo "Exactly one deployed app restored: $1"
                restored=1
                break
            fi
            sleep 1
        done
        [ "$restored" = 1 ] || { echo 'Deployed app restoration failed. Lock retained for the lead.'; exit 1; }
    fi
    [ "$knobs_ok" = 1 ] || { echo 'Tunable restore verification failed. Lock retained for the lead.'; exit 1; }
    if [ "$(awk 'NR==1{print $1}' /tmp/panel.lock/owner)" = kms-tune ]; then
        rm -rf /tmp/panel.lock
        echo RELEASED
    fi
    exit "$rc"
}

[ "$(awk 'NR==1{print $1}' /tmp/panel.lock/owner)" = kms-tune ] || exit 75
mkdir -p "$R" "$E" "$U/snapshots"
trap cleanup EXIT
trap 'exit 124' TERM HUP INT
safe
[ "$(memory)" -ge 73728 ] || { echo 'Preflight MemAvailable below 72 MiB'; exit 1; }
read_knobs >"$E/tunables.before"
saved=1
cat "$E/tunables.before"
grep -E '^(MemAvailable|CmaReleased):' /proc/meminfo
set -- $(normal)
[ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]
rm -f "$R/fake-posts.log" "$R/fbcon"
printf '{}\n' >"$R/fake.json"
python -B "$U/tools/fakemoon.py" >"$E/fakemoon.log" 2>&1 & proxy=$!
python -B "$U/tools/panel_ready.py" proxy "$proxy" 7199
started=$(awk 'NR==1{print $2}' /tmp/panel.lock/owner)
leader=$$
(
    while [ "$(( $(date +%s) - started ))" -lt 425 ]; do
        stock && camera && [ "$(memory)" -gt 61440 ] || break
        sleep 3
    done
    kill -TERM "$leader" 2>/dev/null || :
) & guard=$!
stopped=1
(cd "$DEP" && sh app.sh stop)
[ -z "$(normal)" ]

touch_arm() {
    local label=$1 source=$2
    rm -f "$R/ready" "$R/app.log" "$R/app.pid"
    (
        cd "$U/$source"
        export KOBRA_PROFILE_STARTUP=1
        exec nice -n 0 python -B panel_app.py "$E/$label.flush"
    ) >"$E/$label.app" 2>&1 & child=$!
    python -B "$U/tools/panel_ready.py" app "$child" "$R"
    [ "$(memory)" -gt 67584 ] || { echo 'Not enough headroom for the pixel sampler'; exit 1; }
    nice -n 5 python -B "$U/tools/panel_probe.py" "$label" "$U/snapshots" >"$E/$label.touch" &
    sampler=$!
    wait "$sampler"
    sampler=
    stop_child
    restore_console
    [ ! -f "$R/app.log" ] || cp "$R/app.log" "$E/$label.app.log"
    [ ! -s "$R/fake-posts.log" ]
    safe
}

slide_arm() {
    local label=$1 source=$2 count=$3
    [ "$(memory)" -gt 69632 ] || { echo 'Not enough headroom for the slide sampler'; exit 1; }
    PYTHONPATH="$U/$source" nice -n 0 python -B "$U/tools/panel_slide.py" "$label" "$U/snapshots" "$count" \
        >"$E/$label.slide" 2>"$E/$label.slide.err" & child=$!
    wait "$child"
    child=
    restore_console
    safe
}

for label in A1 B1 B2 A2; do
    case "$label" in A*) source=base;; *) source=app;; esac
    echo "ARM $label $source"
    touch_arm "$label" "$source"
    slide_arm "$label" "$source" 12
done

irq() { awk '/^[[:space:]]*37:/{print $2}' /proc/interrupts; }
extra() {
    local label=$1 path=$2 value=$3
    echo "WINDOW $label begin"
    if [ "$path" != none ]; then
        kms_tunable apply "$label" "$path" 1 "$value"
        read_knobs
    fi
    irq >"$E/$label.irq_before"
    slide_arm "$label" app 14
    irq >"$E/$label.irq_after"
    if [ "$path" != none ]; then
        kms_tunable restore "$label" "$path"
    fi
    read_knobs >"$E/$label.restored"
    cmp -s "$E/tunables.before" "$E/$label.restored"
    echo "WINDOW $label end"
}

extra control1 none x
extra compaction "$vm" 0
extra vblank "$vblank" 200
if [ "${KMS_NETWORK_OK:-0}" = 1 ]; then
    extra budget_usecs "$usecs" 2000
    extra budget "$packets" 64
else
    echo 'Network knobs skipped: no paired LAN camera and :7125 RTT preflight'
fi
extra control2 none x
echo 'Completed panel work'
