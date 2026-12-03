#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'cd /tmp/stockload && PYTHONDONTWRITEBYTECODE=1 python -' <<'PY'
import json
import os
import subprocess

import runner

_, health = runner.health()
print(json.dumps(health))
print('camera monitor', runner.command_pids('mjpg_monitor.sh'))
print('GoKlipper priority above nice 0', runner.all_gklib_threads_above_zero())
print('Moonraker log readable', runner.moon_log_start() is not None)
child = subprocess.Popen(['nice', '-n', '10', 'sleep', '3'])
try:
    import time
    time.sleep(.2)
    print('absolute nice before app exec', os.getpriority(os.PRIO_PROCESS, child.pid))
finally:
    child.terminate()
    child.wait()
PY
