#!/bin/bash
set -euo pipefail
started=${1:?expected design3d lock timestamp}
[[ $started =~ ^[0-9]+$ ]]
ssh kobra "DESIGN3D_EXPECTED_STARTED=$started sh -s" <<'SH'
set -eu
expected="design3d $DESIGN3D_EXPECTED_STARTED"
[ "$(cat /tmp/panel.lock/owner 2>/dev/null)" = "$expected" ]
deployed=/useremain/home/rinkhals/apps/90-kobra-ui
known=$(cat /tmp/kobra-ui-app.pid)
normal=
for pid in $(ps | awk '/python main[.]py$/ {print $1}'); do
    if [ "$(readlink "/proc/$pid/cwd" 2>/dev/null || true)" = "$deployed" ] &&
        [ "$(tr '\000' ' ' < "/proc/$pid/cmdline" 2>/dev/null || true)" = 'python main.py ' ]; then
        [ -z "$normal" ] || exit 1
        normal=$pid
    fi
done
[ "$normal" = "$known" ]
ps | grep -q '[K]3SysUi'
for path in /proc/[0-9]*/cwd; do
    case "$(readlink "$path" 2>/dev/null || true)" in
        /tmp/design3d|/useremain/tmp/design3d/*) echo "Test process still running: $path" >&2; exit 1 ;;
    esac
done
[ "$(cat /tmp/panel.lock/owner)" = "$expected" ]
printf 'restored one deployed app %s cwd %s\n' "$normal" "$deployed"
rm -rf /tmp/design3d /useremain/tmp/design3d
rm -rf /tmp/panel.lock
echo 'released design3d lock'
SH
