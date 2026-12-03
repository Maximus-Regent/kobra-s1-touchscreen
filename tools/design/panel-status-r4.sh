#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == cleanup ]]; then
    ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
        if grep -q "^design " /tmp/panel.lock/owner 2>/dev/null; then exit 1; fi
        dir=/useremain/tmp/design/r4
        test "$(readlink -f "$dir")" = "$dir" || exit 1
        for f in /tmp/design/app.pid /tmp/design/proxy.pid /tmp/design/run.pid; do
            if [ -e "$f" ]; then exit 1; fi
        done
        rm -rf "$dir"
        rm -f /tmp/design/app.log /tmp/design/app.log.1 /tmp/design/proxy.log /tmp/design/run.log /tmp/design/ktouch.py
        rmdir /tmp/design 2>/dev/null || true
    '
    exit
fi
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
    grep "^MemAvailable:" /proc/meminfo
    ps | grep "[K]3SysUi"
    for p in $(ps | grep "python main.py" | grep -v grep | awk "{print \$1}"); do readlink /proc/$p/cwd; done
    cat /tmp/panel.lock/owner /tmp/panel.next 2>/dev/null || true
    for f in /tmp/design/app.pid /tmp/design/proxy.pid /tmp/design/run.pid; do
        if [ -s "$f" ]; then
            p=$(cat "$f")
            printf "%s %s " "$f" "$p"
            readlink /proc/$p/cwd || true
        fi
    done
'
if [[ ${1:-} == logs ]]; then
    ssh -o BatchMode=yes -o ConnectTimeout=6 kobra '
        cd /useremain/tmp/design/r4 || exit 1
        for f in frame.request frame.error capture.json posts.log; do
            if [ -f "$f" ]; then printf "%s\n" "$f"; cat "$f"; fi
        done
        for f in /tmp/design/run.log /tmp/design/app.log /tmp/design/proxy.log; do
            if [ -f "$f" ]; then printf "%s\n" "$f"; tail -26 "$f"; fi
        done
    '
fi
