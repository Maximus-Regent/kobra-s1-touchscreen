#!/bin/sh
# Runs on the printer. Standard input carries the test copies as a tar stream.
set -eu
R=/tmp/pipeline
U=/useremain/tmp/pipeline
DEP=/useremain/home/rinkhals/apps/90-kobra-ui
OUT=$U/fix-results
[ "${SCOPE:-matrix}" != recovery ] || OUT=$U/fix-recovery-results
export KOBRA_MOONRAKER=http://127.0.0.1:7199
export KOBRA_FBCON_STATE="$R/fbcon"
export TZ='EST5EDT,M3.2.0,M11.1.0'

ma() { awk '/^MemAvailable:/{print $2}' /proc/meminfo; }
k3() { ps | grep -q '[K]3SysUi'; }
python_pids() {
    for process in /proc/[0-9]*; do
        [ "$(readlink "$process/cwd" 2>/dev/null)" = "$DEP" ] || continue
        tr '\000' ' ' < "$process/cmdline" 2>/dev/null | grep -q '^python main.py' && echo "${process##*/}"
    done
}
test_app= proxy= watchdog= holder=
normal_stopped=0

stop_test() {
    if [ -n "$test_app" ]; then
        kill -TERM "$test_app" 2>/dev/null || true
        for _ in 1 2; do
            kill -0 "$test_app" 2>/dev/null || break
            sleep 1
        done
        kill -KILL "$test_app" 2>/dev/null || true
        wait "$test_app" 2>/dev/null || true
        test_app=
    fi
    if [ -f "$R/fbcon" ]; then
        python "$U/fix-candidate/kms_restore.py"
    fi
}

cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP INT TERM
    [ -z "$watchdog" ] || kill -TERM "$watchdog" 2>/dev/null || true
    [ -z "$holder" ] || kill -TERM "$holder" 2>/dev/null || true
    if [ -n "$proxy" ]; then
        kill -TERM "$proxy" 2>/dev/null || true
        wait "$proxy" 2>/dev/null || true
    fi
    if [ "$normal_stopped" = 1 ]; then
        stop_test || rc=1
    fi
    rm -f "$R/app.pid" "$R/ready" "$R/request" "$R/request.tmp" "$R/fake.json"
    if [ "$normal_stopped" = 1 ]; then
        if ! k3; then
            echo 'RESTORE BLOCKED: K3SysUi disappeared. Lead recovery required.'
            exit 1
        fi
        sh "$DEP/app.sh" start
        for _ in $(seq 1 32); do
            set -- $(python_pids)
            if [ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]; then
                echo "Restored exactly one deployed app: $1"
                break
            fi
            sleep 1
        done
        if [ "$#" -ne 1 ] || [ "$1" != "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]; then
            echo 'RESTORE BLOCKED: expected exactly one deployed app. Lead recovery required.'
            exit 1
        fi
    fi
    if [ "$(awk 'NR==1{print $1}' /tmp/panel.lock/owner)" = pipeline ]; then
        rm -rf /tmp/panel.lock
        echo 'Released pipeline panel lock'
    fi
    exit "$rc"
}

k3 || { echo 'K3SysUi missing; refusing panel access'; exit 1; }
[ "$(ma)" -ge 71680 ] || { echo 'Insufficient headroom'; exit 1; }
head=$(awk 'NR==1{print $1}' /tmp/panel.next 2>/dev/null || true)
[ "$head" = pipeline ] || { echo "FIFO head is $head"; exit 75; }
mkdir /tmp/panel.lock 2>/dev/null || { cat /tmp/panel.lock/owner; exit 75; }
printf 'pipeline %s\n' "$(date +%s)" >/tmp/panel.lock/owner
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
sed -i 1d /tmp/panel.next
[ -s /tmp/panel.next ] || rm -f /tmp/panel.next
echo "Acquired pipeline panel at $(date +%s), $(ma) KiB available"

# Safety cutoff includes reserve for the restoration. Only the test processes
# are terminated. The shell's EXIT trap does the deployed restart.
owner=$$
(
    for _ in $(seq 1 390); do
        sleep 1
        if [ "$(ma)" -le 63488 ] || ! k3; then
            echo "Panel reserve / stock process guard tripped: $(ma) KiB"
            kill -TERM "$owner"
            exit 1
        fi
    done
    echo 'Panel deadline reached'
    kill -TERM "$owner"
) &
watchdog=$!

mkdir -p "$R" "$OUT"
tar -xf - -C "$U"
for variant in fix-baseline fix-candidate; do
    ln -sfn "$DEP/fonts" "$U/$variant/fonts"
done
cd "$U/fix-tools"

set -- $(python_pids)
[ "$#" -eq 1 ] && [ "$1" = "$(cat /tmp/kobra-ui-app.pid 2>/dev/null)" ]
gklib=$(ps | awk '$5 == "./gklib" {print $1}')
[ -n "$gklib" ]
normal_stopped=1
sh "$DEP/app.sh" stop
for _ in $(seq 1 8); do
    [ -z "$(python_pids)" ] && break
    sleep 1
done
[ -z "$(python_pids)" ]

python pipeline_fakemoon.py >"$R/proxy.log" 2>&1 &
proxy=$!
for _ in $(seq 1 12); do
    if ! kill -0 "$proxy" 2>/dev/null; then
        cat "$R/proxy.log"
        exit 1
    fi
    if wget -q -T 2 -O "$R/print-state" "$KOBRA_MOONRAKER/printer/objects/query?print_stats=state" 2>"$R/proxy-start.log"; then
        break
    fi
    sleep 1
done
[ -s "$R/print-state" ] || { cat "$R/proxy-start.log" "$R/proxy.log"; exit 1; }
python - "$R/print-state" <<'PY'
import json, sys
with open(sys.argv[1]) as state:
    assert json.load(state)['result']['status']['print_stats']['state'] in {
        'standby', 'complete', 'cancelled', 'error'
    }, 'Only benchmark an idle printer'
PY

start_test() {
    label=$1
    variant=$2
    priority=$3
    rm -f "$R/ready" "$R/request" "$R/app.pid"
    nice -n "$priority" python "$U/fix-tools/fix_panel_app.py" "$U/fix-$variant" \
        "$OUT/$label.trace.json" >"$OUT/$label.out" 2>&1 &
    test_app=$!
    for _ in $(seq 1 20); do
        kill -0 "$test_app"
        [ ! -s "$R/ready" ] || break
        sleep 1
    done
    [ "$(cat "$R/app.pid")" = "$test_app" ]
    echo "$label initialized: $(cat "$R/ready"), $(ma) KiB"
    if [ "$variant" = candidate ]; then
        [ "$(cat "$R/ready")" = "${4:-KMS page flip}" ]
    fi
}

session_arm() {
    start_test "$1" "$2" "$3"
    timeout -t 30 python fix_panel_probe.py lat "$1" 12 "$gklib"
    stop_test
}

if [ "${SCOPE:-matrix}" = matrix ]; then
    session_arm base-r1 baseline 10
    session_arm candidate-r1 candidate 10
    session_arm candidate-nice0-r1 candidate 0
    session_arm base-r2 baseline 10
    session_arm candidate-nice0-r2 candidate 0
    session_arm candidate-r2 candidate 10
fi

failures=0
for variant in baseline candidate; do
    start_test "$variant-edges" "$variant" 10
    timeout -t 12 python fix_panel_probe.py edges "$variant-edges" || failures=1
    if [ "$variant" = candidate ] && [ "${SCOPE:-matrix}" = matrix ]; then
        timeout -t 7 python fix_panel_probe.py pace "$variant-edges" || failures=1
    fi
    stop_test
done

wait_holder() {
    for _ in $(seq 1 8); do
        [ ! -s "$R/holder.log" ] || break
        kill -0 "$holder" 2>/dev/null || break
        sleep 1
    done
    cat "$R/holder.log"
    grep -q "master=$1" "$R/holder.log"
}

# A competing master leaves the fbdev app visible. After its departure the
# next idle retry should initialize KMS without a process restart.
if [ "${SCOPE:-matrix}" = matrix ]; then
    python rp.py hold 45 >"$R/holder.log" 2>&1 &
    holder=$!
    wait_holder 1
    start_test candidate-retry candidate 10 fbdev
    kill -TERM "$holder" 2>/dev/null || true
    wait "$holder" 2>/dev/null || true
    holder=
    for _ in $(seq 1 14); do
        res=$(python rp.py fb)
        case "$res" in
            *"python active=1") break ;;
        esac
        sleep 1
    done
    case "$res" in
        *"python active=1") echo "KMS retry succeeded: $res at $(ma) KiB" ;;
        *) echo "KMS retry did not take over: $res"; exit 1 ;;
    esac
    stop_test
    python rp.py fb | grep '\[fbcon\].*active=1'
fi

if [ "${SCOPE:-matrix}" = recovery ]; then
    for action in term hard-exit; do
        start_test "candidate-$action" candidate 10
        python fix_panel_probe.py dim "candidate-$action"
        if [ "$action" = term ]; then
            kill -TERM "$test_app"
            expected=0
        else
            printf 'hard-exit\n' > "$R/request.tmp"
            mv -f "$R/request.tmp" "$R/request"
            expected=3
        fi
        actual=0
        wait "$test_app" || actual=$?
        test_app=
        [ "$actual" -eq "$expected" ]
        python rp.py fb | grep '\[fbcon\].*active=1'
        [ "$(cat /sys/class/backlight/backlight/brightness)" = 255 ]
        echo "$action restored fbcon and backlight 255 before supervisor helper"
    done
fi

# Confirm an actual surviving, non-master diagnostic opener does not prevent
# the supervisor helper from restoring a bright fbcon after SIGKILL.
start_test candidate-recovery candidate 10
python rp.py hold 45 >"$R/holder.log" 2>&1 &
holder=$!
wait_holder 0
python fix_panel_probe.py dim candidate-recovery
brightness=$(cat /sys/class/backlight/backlight/brightness)
echo "Recovery test dimmed to $brightness"
[ "$brightness" = 70 ]
kill -STOP "$test_app"
before=$(md5sum /dev/fb0 | awk '{print $1}')
kill -KILL "$test_app"
wait "$test_app" 2>/dev/null || true
test_app=
python rp.py fb
python "$U/fix-candidate/kms_restore.py"
python rp.py fb | grep '\[fbcon\].*active=1'
after=$(md5sum /dev/fb0 | awk '{print $1}')
[ "$before" = "$after" ]
[ "$(cat /sys/class/backlight/backlight/brightness)" = 255 ]
echo "SIGKILL + non-master opener: recovered fbcon, backlight 255, mirrored digest $after"
kill -TERM "$holder" 2>/dev/null || true
holder=
exit "$failures"
