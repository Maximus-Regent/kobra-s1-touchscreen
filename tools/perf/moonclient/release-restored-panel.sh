#!/usr/bin/env bash
set -euo pipefail
expected='moonclient 1796257734'
ssh -o BatchMode=yes -o ConnectTimeout=6 kobra "expected='$expected'; $(cat <<'SH'
set -eu
lock=/tmp/panel.lock
stage=/useremain/tmp/moonclient/paired
test "$(cat "$lock/owner")" = "$expected"
stock=$(ps | awk '$5 == "./K3SysUi" && $4 ~ /^T/ { print $1 }')
test -n "$stock"
python -B "$stage/panel_state.py" normal "$stock"
python -B - "$lock" "$expected" <<'PY'
from pathlib import Path
import sys

lock, expected = Path(sys.argv[1]), sys.argv[2]
owner = lock / 'owner'
if owner.read_text().strip() != expected:
    raise SystemExit('owner changed')
owner.unlink()
try:
    lock.rmdir()
except OSError:
    owner.write_text(expected + '\n')
    raise
PY
printf '%s\n' "Released $expected with one deployed app and verified exclusive touch grab"
test ! -L /useremain/tmp/moonclient
test ! -L "$stage"
rm -r "$stage"
rm -f /tmp/moonclient/app.pid /tmp/moonclient/app.log /tmp/moonclient/app.log.1
python -B - <<'PY'
from pathlib import Path
for name in ('/tmp/moonclient', '/useremain/tmp/moonclient'):
    try:
        Path(name).rmdir()
    except OSError:
        pass
PY
SH
)"
