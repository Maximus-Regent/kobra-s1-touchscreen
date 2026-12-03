#!/usr/bin/env bash
# Finish cleanup from paired-native after BusyBox lacked rmdir.
set -euo pipefail
render=/home/z/kobra/scratch/perf/render
read -r track lock_time < "$render/results/paired-native/owner"
[[ $track = render && $lock_time =~ ^[0-9]+$ ]]
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra "python - '$lock_time'" <<'PY'
import sys
from pathlib import Path

lock = Path('/tmp/panel.lock')
if not lock.exists():
    raise SystemExit('Lock was already released')
pid = Path('/tmp/kobra-ui-app.pid').read_text().strip()
deployed = Path('/useremain/home/rinkhals/apps/90-kobra-ui')
assert Path('/proc', pid, 'cwd').readlink() == deployed
assert not lock.is_symlink() and not list(lock.iterdir())
assert lock.stat().st_mtime >= int(sys.argv[1])
lock.rmdir()
print('Released the empty render lock. Deployed app PID:', pid)
PY
