#!/bin/sh
set -eu
cd /useremain/tmp/files-fast
owner=$1
test "$(cat /tmp/panel.lock/owner)" = "$owner"
stock=
runner=
watchdog=
cleanup() {
    if [ -n "$watchdog" ]; then kill "$watchdog" 2>/dev/null || true; fi
    if [ -n "$runner" ]; then
        kill -TERM "$runner" 2>/dev/null || true
        wait "$runner" || true
    fi
    if [ "$(cat /tmp/panel.lock/owner 2>/dev/null)" != "$owner" ]; then return; fi
    if [ -n "$stock" ] && python -B panel_state.py normal "$stock" >/dev/null; then
        python -B -c 'from pathlib import Path; p=Path("/tmp/panel.lock"); (p/"owner").unlink(); p.rmdir()'
    else
        printf 'BROKEN %s\n' "$owner" > /tmp/panel.lock/owner
    fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
stock=$(ps | awk '$5 == "./K3SysUi" {print $1}')
test -n "$stock"
seconds=$((416 - $(date +%s) + ${owner#files-fast }))
test "$seconds" -gt 0
python -B panel-measure.py "$stock" > panel.jsonl 2> panel.err &
runner=$!
(sleep "$seconds"; kill -TERM "$runner" 2>/dev/null || true) &
watchdog=$!
status=0
wait "$runner" || status=$?
runner=
exit "$status"
