#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
ssh -o BatchMode=yes -o ServerAliveInterval=10 kobra 'cd /tmp/stockload && PYTHONDONTWRITEBYTECODE=1 nice -n 15 python -' \
   >results/camera-recovery.jsonl 2>results/camera-recovery.log <<'PY'
import signal
import time

import runner

for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, runner.interrupted)
owner = runner.read(runner.PANEL / 'owner')
if not owner.startswith('stockload '):
    raise RuntimeError('Cannot recover a lock assigned to another track')
runner.lock_line = owner
runner.started = time.monotonic() - (time.time() - int(owner.split()[1]))
try:
    before, others = runner.normal_pids()
    if len(before) != 1 or others or not runner.touch_grabbed():
        raise RuntimeError('Deployed app has not recovered')
    runner.log('Deployed app and exclusive touch grab verified')
    if time.monotonic() - runner.started < 340:
        runner.measured('services-A')
        with runner.camera_off():
            runner.measured('camera-off')
        runner.measured('services-A2')
finally:
    runner.restore()
    (runner.ROOT / 'active').unlink(missing_ok=True)
PY
