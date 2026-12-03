#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Supply the exact staged shipping archive}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
out=results/$name

run() {
    local log=$1
    shift
    if ! "$@" >"$out/$log" 2>&1; then
        tail -20 "$out/$log" >&2
        return 1
    fi
    printf 'Passed %s\n' "$log"
}

run archive-check.log bash check-joint-archive.sh "$name"
run startup-order.log bash check-joint-startup-order.sh "$name"
run gesture-host.log bash check-joint-gesture.sh "$name"
run controls-host.log bash check-joint-controls.sh "$name"
run fallback-host.log env FX60_HOST_VALIDATE_NAV=1 FX60_HOST_EXPECT_CUT=1 \
    bash check-joint-boot.sh "$name" fade
run dry-run.log bash dry-joint.sh "$name"
