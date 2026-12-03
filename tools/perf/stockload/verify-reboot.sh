#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'cd /tmp/stockload && PYTHONDONTWRITEBYTECODE=1 python -' \
    <<'PY' | tee results/k3-reboot-restore.log
import runner

deployed, others = runner.normal_pids()
assert len(deployed) == 1 and not others and runner.touch_grabbed()
assert runner.camera_responds()
print('Paused stock UI PID', runner.stock_pid())
print('Verified sole deployed UI and exclusive touch grab, PID', deployed[0])
print('Verified restored camera JPEG and idle Moonraker', runner.idle_state())
PY
