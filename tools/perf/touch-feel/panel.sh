#!/bin/bash
set -eu
cd "$(dirname "$0")"
U=/useremain/tmp/touch-feel
ssh_panel=(ssh -o BatchMode=yes -o ConnectTimeout=5 kobra)

pack() {
    test -f ../../integ/READY
    test -s PATCH-INTEG.diff
    work=$(mktemp -d /tmp/touch-feel-panel.XXXXXX)
    trap 'rm -r -- "$work"' EXIT
    cp evdev_info.py panel_fixture.py panel_proxy.py panel_replay.py panel_rp.py panel_wait.py panel-session.sh traces.py \
        ../../review/pipeline/rp.py "$work/"
    for arm in base app; do
        mkdir "$work/$arm"
        cp "$arm/"*.py "$work/$arm/"
        sed -i 's@/tmp/kobra-ui-app.pid@/tmp/touch-feel/app.pid@g;
                s@/tmp/kobra-ui.log@/tmp/touch-feel/app.log@g' "$work/$arm/main.py"
    done
    tar -cf "$work/arms.tar" -C "$work" base app evdev_info.py panel_fixture.py panel_proxy.py \
        panel_replay.py panel_rp.py panel_wait.py panel-session.sh traces.py rp.py
}

run() {
    "${ssh_panel[@]}" "$(cat panel-acquire.sh)" <"$work/arms.tar"
}

collect() {
    scp -r "kobra:$U/evidence/." evidence/
}

case "${1:-}" in
    queue)
        "${ssh_panel[@]}" 'sh -s' <<'SH'
set -eu
ps | grep -q '[K]3SysUi' || { echo 'K3SysUi missing'; exit 1; }
if ! grep -q '^touch-feel ' /tmp/panel.next 2>/dev/null; then
    printf 'touch-feel %s\n' "$(date +%s)" >>/tmp/panel.next
fi
SH
        ;;
    run)
        pack
        run
        ;;
    wait-run)
        pack
        while :; do
            status=$("${ssh_panel[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next') || {
                rc=$?
                if [ "$rc" -eq 255 ]; then exit "$rc"; fi
            }
            if [[ $status =~ ^touch-feel\ [0-9]+$ ]]; then
                rc=0
                run || rc=$?
                if [ "$rc" != 75 ]; then
                    collect || true
                    exit "$rc"
                fi
            fi
            printf '%s %s\n' "$(date -Is)" "${status//$'\n'/ | }"
            sleep 46
        done
        ;;
    collect)
        collect
        ;;
    *) echo 'Usage: panel.sh queue|run|wait-run|collect' >&2; exit 2 ;;
esac
