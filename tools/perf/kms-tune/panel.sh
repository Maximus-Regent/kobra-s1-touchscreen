#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
U=/useremain/tmp/kms-tune
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=8 kobra)
action=${1:?stage or wait}

if [[ $action == stage ]]; then
    mkdir -p staged/{base,app,tools}
    cp l8-base/*.py staged/base/
    cp l8-app/*.py l8-app/kms-tunables.sh staged/app/
    for arm in base app; do
        cp panel_app.py ../instant-nav/build/{fx_snapshot,libinstant_fx}.so "staged/$arm/"
    done
    sed -i 's@/tmp/kobra-ui-app.pid@/tmp/kms-tune/app.pid@g; s@/tmp/kobra-ui.log@/tmp/kms-tune/app.log@g' staged/{base,app}/main.py
    cp panel-session.sh panel_ready.py panel_probe.py panel_slide.py ../instant-nav/build/libinstant_fx.so staged/tools/
    cp ../../fakemoon.py ../../fakemoon_ws.py l8-base/moonwire.py staged/tools/
    sed 's/^main()$/if __name__ == "__main__": main()/' ../../review/pipeline/rp.py > staged/tools/rp.py
    tar -cf panel-stage.tar.next -C staged .
    mv panel-stage.tar.next panel-stage.tar
    exit 0
fi

[[ $action == wait && -s panel-stage.tar ]]
exec 9>waiter.lock
flock -n 9
mkdir -p evidence
out=$(mktemp -d "$PWD/evidence/pair-XXXXXX")
printf 'Evidence directory %s\n' "$out"
pre_session=0
finish() {
    if [[ $pre_session == 1 ]]; then
        "${ssh_cmd[@]}" 'test "$(cut -d" " -f1 /tmp/panel.lock/owner 2>/dev/null)" != kms-tune || rm -rf /tmp/panel.lock'
    fi
}
trap finish EXIT
trap 'exit 124' INT TERM HUP

# This process is already the sole local waiter when it appends its FIFO line.
enqueued=0
while true; do
    status=$("${ssh_cmd[@]}" "
        ps | awk '\$4 ~ /^T/ && \$5 ~ /(^|\\/)K3SysUi\$/ {ok=1} END{exit !ok}' || { echo STOCK_MISSING; exit; }
        if [ $enqueued -eq 0 ]; then
            grep -q '^kms-tune ' /tmp/panel.next 2>/dev/null ||
                printf 'kms-tune %s\\n' \"\$(date +%s)\" >>/tmp/panel.next
        fi
        head=\$(head -1 /tmp/panel.next 2>/dev/null)
        if ! grep -q '^kms-tune ' /tmp/panel.next 2>/dev/null; then
            echo ENTRY_MISSING
        elif [ \"\${head%% *}\" = kms-tune ] && [ ! -d /tmp/panel.lock ]; then
            echo YOUR_TURN
        else
            printf 'head=%s owner=%s\\n' \"\$head\" \"\$(cat /tmp/panel.lock/owner 2>/dev/null)\"
        fi
    ") || status=SSH_FAILED
    printf '%s %s\n' "$(date +%T)" "$status"
    case "$status" in
        STOCK_MISSING|ENTRY_MISSING) exit 1;;
        YOUR_TURN)
            # No candidate bytes are unpacked until mkdir succeeds and our
            # own FIFO line is removed under the lock.
            if "${ssh_cmd[@]}" "
                set -eu
                [ \"\$(awk 'NR==1{print \$1}' /tmp/panel.next 2>/dev/null)\" = kms-tune ] || exit 75
                ps | awk '\$4 ~ /^T/ && \$5 ~ /(^|\\/)K3SysUi\$/ {ok=1} END{exit !ok}' || exit 75
                [ \"\$(awk '/^MemAvailable:/{print \$2}' /proc/meminfo)\" -ge 73728 ] || exit 75
                mkdir /tmp/panel.lock || exit 75
                trap 'rm -rf /tmp/panel.lock' EXIT
                printf 'kms-tune %s\\n' \"\$(date +%s)\" >/tmp/panel.lock/owner
                sed -i 1d /tmp/panel.next
                [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
                mkdir -p '$U'
                tar -xf - -C '$U'
                ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$U/app/fonts'
                ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts '$U/base/fonts'
                trap - EXIT
                echo ACQUIRED
            " < panel-stage.tar; then
                pre_session=1
                break
            else
                rc=$?
                [[ $rc -eq 75 ]] || exit "$rc"
            fi
            ;;
    esac
    [[ $status == SSH_FAILED ]] || enqueued=1
    sleep 45
done

exec bash run-held.sh "${out##*/}"
