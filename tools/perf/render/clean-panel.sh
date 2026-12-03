#!/usr/bin/env bash
# Remove the render track's staged files after results have been pulled.
set -euo pipefail
exec 9>/tmp/kobra-bench-render.run
flock -n 9
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    set -e
    root=/useremain/tmp/render
    if grep -Eq "^(BROKEN )?render " /tmp/panel.lock/owner /tmp/panel.next 2>/dev/null; then
        echo "A render session still owns or is waiting for the panel." >&2
        exit 1
    fi
    [ -d "$root" ] || exit 0
    [ "$(readlink -f "$root")" = "$root" ]
    [ ! -L "$root/.bench" ]
    for process in /proc/[0-9]*/cwd; do
        location=$(readlink "$process" 2>/dev/null || true)
        case "$location" in
            "$root"|"$root"/*|/tmp/render|/tmp/render/*)
                echo "A render process is still running." >&2
                exit 1
                ;;
        esac
    done
    for entry in "$root"/.[!.]* "$root"/* "$root/.bench"/*; do
        case "$entry" in
            "$root/.bench"|"$root/.bench/last-release") continue ;;
        esac
        rm -rf -- "$entry"
    done
    if [ "$(readlink -f /tmp/render 2>/dev/null || true)" = /tmp/render ]; then
        rm -rf -- /tmp/render/bench-paired-final
    fi
    python -c "from pathlib import Path; p = Path(\"/tmp/render\"); p.rmdir() if p.is_dir() and not any(p.iterdir()) else None" 2>/dev/null || true
'
