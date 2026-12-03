#!/usr/bin/env bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    cat /tmp/panel.lock/owner 2>/dev/null || true
    ps | grep -E "pipeline|python main.py|panel_bench|bench_app|run_panel|K3SysUi" | grep -v grep || true
    for file in /tmp/pipeline/timing-input8.log /tmp/pipeline/image.log /tmp/pipeline/proxy.log; do
        [ ! -f "$file" ] || tail -n 20 "$file"
    done
    ls /tmp/kobra-ui-app.pid 2>/dev/null || true
'
