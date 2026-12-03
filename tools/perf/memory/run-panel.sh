#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
panel=(ssh -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=5 kobra)
root=/useremain/tmp/memory

case ${1:-} in
    stage)
        base=$(realpath "$2")
        candidate=$(realpath "$3")
        stage=$(mktemp -d /home/z/memory-stage.XXXXXX)
        trap 'rm -r -- "$stage"' EXIT
        mkdir -p "$stage"/{baseline,candidate,tools,fixture/gcodes}
        for variant in baseline candidate; do
            source=$base
            [[ $variant != candidate ]] || source=$candidate
            cp "$source"/*.py "$stage/$variant/"
            for directory in assets artifacts; do
                [[ ! -d $source/$directory ]] || cp -rL "$source/$directory" "$stage/$variant/"
            done
            sed -i -e 's|/tmp/kobra-ui.log|/tmp/memory/app.log|g' \
                -e 's|/tmp/kobra-ui-app.pid|/tmp/memory/app.pid|g' "$stage/$variant/main.py"
        done
        cp profile_memory.py panel_app.py panel_proxy.py panel-taps.py panel-session.sh ../../ktouch.py "$stage/tools/"
        cp /home/z/design-host/r4/gcodes/*.png "$stage/fixture/gcodes/"
        sed -e "s/'width': 512, 'height': 512/'width': 320, 'height': 320/" \
            -e 's|/useremain/tmp/design/|/useremain/tmp/memory/|' \
            -e "s/job not in ('printing', 'paused')/job in ('standby', 'complete', 'cancelled', 'error')/" \
            ../../design/tools/r4_fixture.py > "$stage/tools/panel_fixture.py"
        mkdir -p results
        tar -cf results/panel-input.tar.next -C "$stage" .
        mv -f results/panel-input.tar.next results/panel-input.tar
        ;;
    queue)
        "${panel[@]}" 'sh -s' <<'SH'
set -eu
ps | awk '/[ ]\.\/K3SysUi([ ]|$)/ {print $1; exit}' | grep -q '[0-9]'
grep -q '^memory ' /tmp/panel.next 2>/dev/null ||
    printf 'memory %s\n' "$(date +%s)" >> /tmp/panel.next
SH
        ;;
    dequeue)
        "${panel[@]}" 'sh -s' <<'SH'
set -eu
if grep -q '^memory ' /tmp/panel.next 2>/dev/null; then
    sed -i '/^memory /d' /tmp/panel.next
    echo 'Pulled the memory queue entry.'
fi
busybox --list | grep -E '^(usleep|wget)$' || true
SH
        ;;
    run)
        mkdir -p results/panel
        rc=0
        "${panel[@]}" "$(cat acquire-panel.sh)" < results/panel-input.tar 2>&1 |
            tee results/panel/session.log || rc=$?
        if grep -q '^Memory panel staged,' results/panel/session.log; then
            "${panel[@]}" "tar -cf - -C '$root/results' ." | tar -xf - -C results/panel
        fi
        exit "$rc"
        ;;
    *)
        echo "Use: $0 stage BASE CANDIDATE | queue | dequeue | run" >&2
        exit 2
        ;;
esac
