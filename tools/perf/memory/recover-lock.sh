#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'sh -s' <<'SH'
set -eu
lock=/tmp/panel.lock
if [ -d "$lock" ] && [ ! -e "$lock/owner" ]; then
    modified=$(date -r "$lock" +%s 2>/dev/null || true)
    [ -n "$modified" ] || modified=$(busybox stat -c %Y "$lock" 2>/dev/null || true)
    [ -n "$modified" ] || modified=0
    if [ "$modified" -ge 1796258310 ] && [ "$modified" -le 1796258315 ] && [ -z "$(ls -A "$lock")" ]; then
        rm -r "$lock"
        echo "Released empty Memory lock, last modified $modified."
    else
        echo "Ownerless lock timestamp $modified requires lead inspection."
        ls -ld "$lock"
    fi
else
    echo "Current lock owner:"
    cat "$lock/owner" 2>/dev/null || true
fi
app=$(cat /tmp/kobra-ui-app.pid 2>/dev/null || true)
if [ -n "$app" ]; then
    printf 'Deployed app PID %s cwd ' "$app"
    readlink "/proc/$app/cwd" || true
fi
busybox timeout --help 2>&1 | head -12
grep MemAvailable /proc/meminfo
SH
