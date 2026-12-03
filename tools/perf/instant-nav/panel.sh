#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
remote=/useremain/tmp/instant-nav
panel=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=8 kobra)
action=${1:?stage, status, queue, wait, run, or collect}
label=${2:-paired-1}
[[ $label =~ ^[A-Za-z0-9_-]+$ ]]

case $action in
    stage)
        bash build.sh
        mkdir -p build/stage/{app,base,tools}
        cp app/*.py build/{fx_snapshot,libinstant_fx}.so panel_app.py build/stage/app/
        cp ../../integ/app/*.py panel_app.py build/stage/base/
        [ -f ../../integ/app/kms_display.py ] || cp app/kms_display.py build/stage/base/
        cp ../../integ/READY build/stage/base/INTEG-READY
        cp panel_fixture.py panel_probe.py panel-session.sh panel-dispatch.sh panel-wait.py build/stage/tools/
        sed 's/^main()$/if __name__ == "__main__": main()/' ../../review/pipeline/rp.py >build/stage/tools/rp.py
        sed -i 's@/tmp/kobra-ui-app.pid@/tmp/instant-nav/app.pid@g; s@/tmp/kobra-ui.log@/tmp/instant-nav/app.log@g' build/stage/{app,base}/main.py
        ;;
    status)
        "${panel[@]}" 'ps | grep "[K]3SysUi"; grep -E "^(MemAvailable|CmaFree|CmaReleased):" /proc/meminfo; cat /tmp/panel.lock/owner /tmp/panel.next 2>/dev/null || true'
        ;;
    queue)
        "${panel[@]}" 'ps | grep -q "[K]3SysUi" && { grep -q "^instant-nav " /tmp/panel.next 2>/dev/null || printf "instant-nav %s\n" "$(date +%s)" >> /tmp/panel.next; }'
        ;;
    wait)
        if [[ ${INSTANT_NAV_KEEP_STAGE:-0} != 1 ]]; then
            bash "$0" stage
        fi
        while true; do
            if position=$("${panel[@]}" 'cat /tmp/panel.lock/owner 2>/dev/null; head -1 /tmp/panel.next 2>/dev/null'); then
                echo "$position"
                if [[ $position != *$'\n'* && ${position%% *} == instant-nav ]]; then
                    rc=0
                    bash "$0" run "$label" || rc=$?
                    if [ "$rc" -ne 75 ]; then
                        bash "$0" collect "$label" || true
                        exit "$rc"
                    fi
                fi
            fi
            sleep 45
        done
        ;;
    run)
        test -s build/stage/base/INTEG-READY
        test -s build/stage/tools/panel-wait.py && test -s build/stage/tools/panel-dispatch.sh || exit 75
        mkdir -p "evidence/$label"
        tar -cf - -C build/stage . | "${panel[@]}" "
            set -eu
            ps | grep -q '[K]3SysUi' || { echo 'K3SysUi missing'; exit 1; }
            [ \"\$(awk '/^MemAvailable:/{print \$2}' /proc/meminfo)\" -gt 73728 ] || exit 75
            [ \"\$(awk 'NR==1{print \$1}' /tmp/panel.next 2>/dev/null)\" = instant-nav ] || exit 75
            mkdir /tmp/panel.lock || exit 75
            printf 'instant-nav %s\\n' \"\$(date +%s)\" >/tmp/panel.lock/owner
            trap 'rm -rf /tmp/panel.lock' EXIT
            sed -i 1d /tmp/panel.next
            [ -s /tmp/panel.next ] || rm -f /tmp/panel.next
            mkdir -p $remote
            tar -xf - -C $remote
            ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts $remote/app/fonts
            ln -sfn /useremain/home/rinkhals/apps/90-kobra-ui/fonts $remote/base/fonts
            trap - EXIT
            exec sh $remote/tools/panel-dispatch.sh $label
        " |& tee "evidence/$label/session.log"
        ;;
    collect)
        mkdir -p "evidence/$label"
        "${panel[@]}" "tar -cf - -C '$remote/results/$label' ." | tar -xf - -C "evidence/$label"
        python3 summarize.py "evidence/$label" | tee "evidence/$label/summary.log"
        ;;
esac
