#!/usr/bin/env bash
set -eu
[[ $# -eq 1 && $1 =~ ^[a-zA-Z0-9_-]+$ ]]
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra "
    cat /tmp/panel.lock/owner 2>/dev/null || true
    ps | grep -E 'panel_bench.py|run_panel.sh|turntable_bench.py' | grep -v grep || true
    tail -n 12 /tmp/pipeline/$1.log 2>/dev/null || true
"
