#!/bin/bash
# Use the guarded shared harness for startup, navigation and the fake Tune dialog.
set -euo pipefail
cd "$(dirname "$0")"
bench=../bench
session=${1:-app-smoke1}
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
[[ -f "$bench/stage.py" && -f "$bench/panel_state.py" ]]

# The synthetic runner records its release on the printer. The shared runner
# enqueues only after staging and validates its own previous slot separately.
while ! ssh -o BatchMode=yes -o ConnectTimeout=8 kobra '
    last=$(cat /tmp/lvglbuild/.bench/last-release 2>/dev/null || echo 0)
    [ "$(( $(date +%s) - last ))" -ge 180 ]'; do
    sleep 30
done
bash "$bench/run-track.sh" lvglbuild "$session" --wait --include artifacts/tuned \
    --rounds 2 --hz 60 --navigation-seconds 2 --only tabs dialog
