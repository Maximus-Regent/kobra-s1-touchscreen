#!/usr/bin/env bash
# Run after all motion results are copied back and the panel lock is released.
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    case "$(cat /tmp/panel.lock/owner 2>/dev/null)" in motion\ *) exit 1 ;; esac
    if grep -q "^motion " /tmp/panel.next 2>/dev/null; then exit 1; fi
    for path in /tmp/motion /useremain/tmp/motion; do
        if [ ! -e "$path" ]; then continue; fi
        [ -d "$path" ] && [ ! -L "$path" ] && [ "$(readlink -f "$path")" = "$path" ] || exit 1
        rm -rf "$path"
    done
    grep "^MemAvailable:" /proc/meminfo
'
