#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
[[ $# -eq 1 && $1 =~ ^[0-9]+$ ]]
owner="pipeline $1"
ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=10 kobra "
    set -eu
    [ \"\$(cat /tmp/panel.lock/owner)\" = '$owner' ]
    deployed=/useremain/home/rinkhals/apps/90-kobra-ui
    tries=0
    while [ \"\$tries\" -lt 120 ]; do
        pid=\$(cat /tmp/kobra-ui-app.pid 2>/dev/null || true)
        if [ -n \"\$pid\" ] && [ \"\$(readlink /proc/\$pid/cwd 2>/dev/null)\" = \"\$deployed\" ] &&
            tr '\000' ' ' < /proc/\$pid/cmdline | grep -q 'python main.py'; then
            echo \"Normal app restored as PID \$pid\"
            [ \"\$(cat /tmp/panel.lock/owner)\" = '$owner' ]
            date +%s > /tmp/pipeline/last-release
            rm -rf /tmp/panel.lock
            exit 0
        fi
        sleep 1
        tries=\$((tries + 1))
    done
    echo 'Normal app is still unavailable. Panel lock retained.' >&2
    exit 1
"
date +%s > results/last-panel-release
