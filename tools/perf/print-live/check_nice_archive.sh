#!/usr/bin/env bash
set -euo pipefail
archive=$1
scratch=$2
work=$(mktemp -d /tmp/print-live-dry.XXXXXX)
runtime=/tmp/print-live
if ! mkdir "$runtime"; then
    rmdir "$work"
    exit 1
fi
mock=
trap 'if [[ -n $mock ]]; then kill "$mock" 2>/dev/null || true; fi; rm -r -- "$runtime" "$work"' EXIT
mkdir "$work/job" "$work/lock"
printf 'print-live %s\n' "$(date +%s)" > "$work/lock/owner"
tar -C "$work/job" -xf "$archive"
ln -s "$scratch/design/assets/src-fonts" "$work/job/app/fonts"
python3 -I -B - "$work/job/tools" <<'PY'
import sys
from unittest.mock import patch

sys.path.insert(0, sys.argv[1])
from panel_proxy import H, Proxy

client = Proxy.__new__(Proxy)
for error in (BrokenPipeError, ConnectionResetError):
    client.close_connection = False
    with patch.object(H, 'send', side_effect=error):
        client.send(200, {})
    assert client.close_connection
PY
gcc -O2 -Wall -Wextra -Werror wake-probe.c -o "$work/wake-host"
export PRINT_LIVE_HOST_CHECK=1 PRINT_LIVE_HOST_LOCK="$work/lock"
export PRINT_LIVE_HOST_ICONS="$scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf"
export PRINT_LIVE_HOST_PROBE="$work/wake-host" PRINT_LIVE_PYTHON=/home/z/venv-design/bin/python
export KOBRA_INSTANT_NAV=0
sleep 45 &
mock=$!
export PRINT_LIVE_GKLIPPER_PID=$mock
failure() {
    find "$work/job" -name '*.log' -o -name '*.out' | while IFS= read -r file; do tail -30 "$file"; done
    for arm in static-1 dynamic-1; do
        printf '%s evidence:\n' "$arm"
        ls "$work/job/$arm" || true
        cat "$work/job/$arm/bursts.json" "$work/job/$arm/boosts.json" 2>/dev/null || true
    done
    exit 1
}
(cd "$work/job" && sh tools/panel-run.sh) || failure
for arm in static-1 dynamic-1; do
    for file in app.ready ready.json dump.ready workers.json boosts.json frames.json bursts.json wake-probe.json rtt.jsonl; do
        test -f "$work/job/$arm/$file" || { echo "Missing $arm/$file"; failure; }
    done
    grep -q '"burst": true' "$work/job/$arm/frames.json" || failure
done
grep -q '"nice": 0' "$work/job/dynamic-1/boosts.json" || failure
test ! -e "$work/lock" || failure
echo 'Exact archive: isolated Python, four-second proxy startup, Print flush, both arms and lock cleanup passed'
