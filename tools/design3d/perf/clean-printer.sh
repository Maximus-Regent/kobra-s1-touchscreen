#!/bin/bash
set -euo pipefail
ssh kobra 'sh -s' <<'SH'
set -eu
owner=$(cat /tmp/panel.lock/owner 2>/dev/null || true)
case "$owner" in design3d\ *) echo 'design3d still owns the panel lock' >&2; exit 1 ;; esac
for path in /proc/[0-9]*/cwd; do
    case "$(readlink "$path" 2>/dev/null || true)" in
        /tmp/design3d|/useremain/tmp/design3d/*)
            echo "Test process still running: $path" >&2
            exit 1 ;;
    esac
done
rm -rf /tmp/design3d /useremain/tmp/design3d
SH
