#!/usr/bin/env bash
set -euo pipefail
session=${1:?session required}
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra "
    cat /tmp/panel.lock/owner 2>/dev/null || true
    tail -n 10 /useremain/tmp/render/bench-$session/runner.log 2>/dev/null || true
    grep 'BENCH GUARD:' /useremain/tmp/render/bench-$session/A/app.out 2>/dev/null | head -n 6 || true
    tail -n 3 /useremain/tmp/render/bench-$session/health.tsv 2>/dev/null || true
    tail -n 10 /useremain/tmp/render/.bench/$session.runner.log 2>/dev/null || true
    tail -n 12 /useremain/tmp/render/bench-results/$session/app.log 2>/dev/null || true
    tail -n 8 /useremain/tmp/render/bench-results/$session/app.out 2>/dev/null || true
    tail -n 3 /useremain/tmp/render/bench-results/$session/health.tsv 2>/dev/null || true
"
