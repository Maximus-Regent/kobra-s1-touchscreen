#!/usr/bin/env bash
# Read the benchmark app's Linux RSS and high-water mark every two seconds.
set -euo pipefail
track=/home/z/kobra/scratch/perf/render
session=${1:?session required}
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
ssh -o BatchMode=yes -o ConnectTimeout=8 -o ServerAliveInterval=5 kobra "
    set -e
    cd /tmp/render/$session
    pid=\$(cat app.pid)
    while [ \"\$(readlink /proc/\$pid/cwd)\" = /tmp/render ]; do
        read up _unused < /proc/uptime
        awk -v t=\"\$up\" '/^VmRSS:/ { rss=\$2 } /^VmHWM:/ { hwm=\$2 }
            END { if (rss) print t, rss, hwm }' /proc/\$pid/status
        sleep 2
    done
" > "$track/$session-rss.tsv"
