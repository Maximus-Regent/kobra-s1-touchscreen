#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    set -eu
    set -- $(cat /tmp/panel.lock/owner)
    [ "$1" = pipeline ]
    for pid in $(ps | awk "/sh run_panel[.]sh/ { print \$1 }"); do
        [ "$(readlink /proc/$pid/cwd 2>/dev/null)" = /tmp/pipeline ] || continue
        echo "Stopping pipeline runner $pid so its trap restores the deployed app"
        kill -TERM "$pid"
    done
'
