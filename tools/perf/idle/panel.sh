#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
options=(-o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=10 -o ServerAliveCountMax=2)
ssh_panel() { ssh "${options[@]}" kobra "$@"; }
archive="$PWD/panel-stage.tar"

case "${1:?choose stage, enqueue, run, or wait}" in
    stage)
        test -f ../../integ/stack/L1-touchfeel/BASE-READY
        test -f PATCH-INTEG.diff
        cmp l1-base/READY ../../integ/stack/L1-touchfeel/BASE-READY
        stage=$(mktemp -d /tmp/idle-stage.XXXXXX)
        trap 'rm -r -- "$stage"' EXIT
        mkdir "$stage/base" "$stage/app"
        cp l1-base/*.py "$stage/base/"
        cp "$stage/base/"*.py "$stage/app/"
        (cd "$stage/app" && patch --fuzz=0 -s -p1 < "$OLDPWD/PATCH-INTEG.diff")
        cp ../bench/panel_state.py panel_probe.py ../../fakemoon.py "$stage/"
        if test -f ../moonclient/fakemoon_ws.py; then
            cp ../moonclient/fakemoon_ws.py ../moonclient/moonwire.py "$stage/"
        fi
        sed -e 's/^main()$/if __name__ == "__main__": main()/' \
            -e '/except (OSError, RuntimeError):/a\                if fbid()[0] != fb or fbid()[1] != "[fbcon]": raise' \
            ../../review/pipeline/rp.py > "$stage/rp.py"
        for arm in base app; do
            cp panel_app.py "$stage/$arm/"
            sed -i -e 's@/tmp/kobra-ui.log@/tmp/idle/app.log@g' \
                   -e 's@/tmp/kobra-ui-app.pid@/tmp/idle/app.pid@g' "$stage/$arm/main.py"
        done
        tar -C "$stage" -cf "$archive.next" .
        mv -f "$archive.next" "$archive"
        cp l1-base/READY PANEL-READY
        ;;
    enqueue)
        test -f "$archive"
        ssh_panel 'ps | grep -q "[K]3SysUi" || exit 76
            if ! grep -q "^idle " /tmp/panel.next 2>/dev/null; then
                echo "idle $(date +%s)" >> /tmp/panel.next
            fi' </dev/null
        ;;
    run)
        test -f "$archive"
        ssh_panel "$(cat panel-dispatch.sh)" < "$archive" | tee results/panel.jsonl
        ;;
    wait)
        while true; do
            if state=$(ssh_panel 'if test -d /tmp/panel.lock; then
                    printf "LOCK "
                    cat /tmp/panel.lock/owner 2>/dev/null || printf "(owner pending)\n"
                else
                    printf "FREE\n"
                fi
                head -1 /tmp/panel.next 2>/dev/null || :' </dev/null); then
                printf '%s\n' "$state" > results/panel-queue-status.txt
                if [[ "$state" == $'FREE\n'idle\ * ]]; then
                    if bash "$0" run; then
                        exit 0
                    else
                        status=$?
                        [ "$status" -eq 75 ] || exit "$status"
                    fi
                fi
            fi
            sleep 45
        done
        ;;
esac
