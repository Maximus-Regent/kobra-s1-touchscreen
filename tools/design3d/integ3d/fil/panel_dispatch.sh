#!/usr/bin/env bash
# Run this file as a script. The log is output only.
set -euo pipefail
kind=${1:?use --dry-run or --panel-go}
out=${2:?output directory}
case "$kind" in --dry-run|--panel-go) ;; *) exit 2 ;; esac
track=$(cd "$(dirname "$0")" && pwd)
root=$(realpath "$track/../../../..")
out=$(realpath -m "$out")
mkdir -p "$out"
work=$(mktemp -d)
owner= ticket= launched=0
started=0
log="$out/dispatch.log"
exec > >(tee "$log") 2>&1

quote() { printf "'%s'" "${1//\'/\'\\\'\'}"; }

invoke() {
    if [[ $kind = --dry-run ]]; then
        env PANEL_DRY_ROOT="$fake" PANEL_DRY_PORT="$port" \
            PANEL_DRY_FAIL="${PANEL_DRY_FAIL:-}" PANEL_DRY_READY_TIMEOUT="${PANEL_DRY_READY_TIMEOUT:-20}" \
            bash -c "$1"
    else
        ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 -o ServerAliveCountMax=2 kobra "$1"
    fi
}

enqueue() {
    local expected=${1:-}
    invoke "line=\$(grep '^design3d ' $queue 2>/dev/null | head -1); if [ -n \"\$line\" ]; then
        [ \"\$line\" = $(quote "$expected") ] || { echo \"Another design3d ticket already exists: \$line\" >&2; exit 1; };
    else
        line=\"design3d \$(date +%s)\"; printf '%s\n' \"\$line\" >> $queue || exit;
    fi; printf '%s\n' \"\$line\""
}

log_ticket() {
    printf 'design3d RE-ENQUEUED %s (printer epoch %s)\n' "$(date '+%H:%M:%S %Z')" "${ticket#* }"
}

cleanup() {
    status=$?
    trap - EXIT
    if [[ -n $owner && $launched = 0 ]]; then
        # Only this branch can release remotely without app restoration.
        invoke "[ \"\$(cat $lock/owner 2>/dev/null)\" != $(quote "$owner") ] || { rm -f -- $lock/owner && rmdir -- $lock; }" || true
    elif [[ -n $ticket && -z $owner ]]; then
        invoke "[ ! -f $queue ] || sed -i '/^$ticket\$/d' $queue" || true
    fi
    if [[ $kind = --dry-run && -s ${fake:-/dev/null}/deployed/fake-deployed.pid ]]; then
        read -r pid < "$fake/deployed/fake-deployed.pid"
        if [[ $(readlink "/proc/$pid/cwd" 2>/dev/null || true) = "$fake/deployed" ]]; then kill "$pid" 2>/dev/null || true; fi
    fi
    rm -r -- "$work"
    exit "$status"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

stage="$work/bundle"
mkdir -p "$stage/base" "$stage/candidate"
base="$root/scratch/integ/stack/L8-pre-kms/app"
test "$(sha256sum "$base/main.py" | cut -d' ' -f1)" = 46b682ece9a929d10b9132c8c7354743e43eaa6614b12b8645e42385ae82f8fc
for arm in base candidate; do
    cp "$base"/*.py "$stage/$arm/"
    cp -R "$base/fonts" "$stage/$arm/"
    cp "$root/scratch/perf/instant-nav/build/fx_snapshot.so" "$stage/$arm/"
    cp "$track/evidence/fresh/$arm-probes.json" "$stage/"
done
patch -s -p1 -d "$stage/candidate" < "$track/FILAMENT.diff"
cmp "$track/main.py" "$stage/candidate/main.py"
fresh="$root/scratch/perf/instant-nav/PATCH-FRESH-DELTA.diff"
test "$(sha256sum "$fresh" | cut -d' ' -f1)" = 5354aee43f4a8ac8320c2b35d95ad96d89c85579f0868d91c42f8adc728ca017
patch -s -p1 -d "$stage/base" < "$fresh"
cp "$stage/base/main.py" "$stage/base/instant_nav.py" "$stage/candidate/"
patch -s -p1 -d "$stage/candidate" < "$track/FILAMENT.diff"
cp "$track/ace_widget.panel-final.py" "$stage/candidate/ace_widget.py"
cp -R "$track/assets" "$stage/candidate/"
for arm in base candidate; do
    sed -i -e 's|/tmp/kobra-ui-app.pid|/tmp/design3d/app.pid|g' \
        -e 's|/tmp/kobra-ui.log|/tmp/design3d/app.log|g' "$stage/$arm/main.py"
done
cp "$track"/{panel_fixture,panel_runner,panel_app}.py "$stage/"
cp "$root/scratch/fakemoon_ws.py" "$base/moonwire.py" "$stage/"
sed 's/^main()$/if __name__ == "__main__":\n    main()/' "$root/scratch/review/pipeline/rp.py" > "$stage/rp.py"
chmod a-w "$stage"/{panel_runner,panel_app,panel_fixture,rp}.py
python3 -B - "$stage" <<'PY'
from pathlib import Path
import sys
for source in Path(sys.argv[1]).rglob('*.py'):
    compile(source.read_bytes(), str(source), 'exec')
PY
tar -czf "$work/bundle.tar.gz" -C "$stage" .
echo "prepared local archive bytes=$(wc -c < "$work/bundle.tar.gz")"

if [[ $kind = --dry-run ]]; then
    fake="$work/fake-printer"
    mkdir -p "$fake/deployed" "$fake/track"
    touch "$fake/K3SysUi"
    printf 'MemAvailable: 100000 kB\n' > "$fake/meminfo"
    case ${PANEL_DRY_RESERVATION:-} in
        future) printf '%s\n' "$(( $(date +%s) + 86400 ))" > "$fake/track/ace-filament-last-release" ;;
        cooldown) date +%s > "$fake/track/ace-filament-last-release" ;;
        ownerless) mkdir "$fake/panel.lock" ;;
        low-memory) printf 'MemAvailable: 61000 kB\n' > "$fake/meminfo" ;;
        '') ;;
        *) exit 2 ;;
    esac
    cat > "$fake/deployed/main.py" <<'PY'
from threading import Event
Event().wait()
PY
    cat > "$fake/deployed/app.sh" <<'SH'
#!/bin/sh
set -eu
case "$1" in
    start) python3 main.py </dev/null >/dev/null 2>&1 & printf '%s\n' "$!" > fake-deployed.pid ;;
    stop) read -r pid < fake-deployed.pid; kill "$pid"; rm -f fake-deployed.pid ;;
esac
SH
    (cd "$fake/deployed" && sh app.sh start)
    port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
    lock=$(quote "$fake/panel.lock") queue=$(quote "$fake/panel.next") temp=$(quote "$fake/track")
    remote=$(quote "$fake/flash")
    run_python=python3 target=dry period=1
else
    lock=/tmp/panel.lock queue=/tmp/panel.next temp=/tmp/design3d
    remote=/useremain/tmp/design3d/ace-filament-speed
    run_python=python target=panel period=45
fi

# This script is the waiter. The archive exists before the ticket is appended.
ticket=$(enqueue)
[[ $ticket =~ ^design3d\ [0-9]+$ ]]
log_ticket
failures=0 saw_head=0 checked_loss=0
while :; do
    poll_status=0
    state=$(invoke "cat $lock/owner 2>/dev/null; head -1 $queue") || poll_status=$?
    printf 'FIFO poll status=%s state=%q\n' "$poll_status" "$state"
    if [[ ${state##*$'\n'} = "$ticket" ]]; then saw_head=1; fi
    if [[ $state = "$ticket" ]] && (( poll_status == 0 )); then
        reserve_status=0
        reserve_result=$(invoke "sh -s -- $lock $queue $temp $target $(quote "$ticket")" < "$track/panel_reserve.sh" 2>&1) || reserve_status=$?
        printf 'reserve status=%s result=%q\n' "$reserve_status" "$reserve_result"
        if (( reserve_status == 0 )); then owner=${reserve_result##*$'\n'}; break; fi
        if (( reserve_status != 75 )); then exit "$reserve_status"; fi
        if (( ++failures == 3 )); then
            echo 'Aborting after three consecutive reservation failures at FIFO head'
            exit 75
        fi
    else
        failures=0
        # A head we saw disappear or a foreign design3d owner warrants one exact ticket lookup.
        if (( ! checked_loss )) && [[ ${state##*$'\n'} != "$ticket" ]] &&
            { (( saw_head )) || [[ ${state%%$'\n'*} =~ ^design3d\ [0-9]+$ ]] || (( poll_status == 1 )); }; then
            checked_loss=1
            replacement=$(enqueue "$ticket")
            if [[ $replacement != "$ticket" ]]; then
                [[ $replacement =~ ^design3d\ [0-9]+$ ]]
                printf 'line lost: %s\n' "$ticket"
                ticket=$replacement
                log_ticket
            fi
        elif (( poll_status != 0 )); then
            exit "$poll_status"
        fi
    fi
    sleep "$period"  # FIFO poll pacing. Hardware checks never run more often than 45 s.
done
[[ $owner =~ ^design3d\ [0-9]+$ ]]
started=$SECONDS
echo "reserved $owner"
if [[ $kind = --panel-go ]]; then remote="$remote/${owner#* }"; fi

invoke "set -e; test \"\$(cat $lock/owner)\" = $(quote "$owner"); test ! -L $remote; test ! -L $temp;
        mkdir -p $temp $remote/session; tar -xzf - -C $remote" < "$work/bundle.tar.gz"
launched=1
rc=0
invoke "cd $remote && PYTHONDONTWRITEBYTECODE=1 $run_python -B panel_runner.py session $(quote "$owner")" || rc=$?
echo "dispatch hold elapsed=$((SECONDS - started))s runner_status=$rc"
invoke "tar -czf - -C $remote/session ." | tar -xzf - -C "$out"
if [[ $kind = --dry-run ]]; then
    test ! -d "$fake/panel.lock"
    read -r restored_pid < "$fake/deployed/fake-deployed.pid"
    test "$(readlink "/proc/$restored_pid/cwd")" = "$fake/deployed"
    echo 'dry dispatch verified restored normal app and released lock'
elif (( rc == 0 )); then
    invoke "test \"\$(cat $lock/owner 2>/dev/null || true)\" != $(quote "$owner") && rm -rf -- $remote"
fi
exit "$rc"
