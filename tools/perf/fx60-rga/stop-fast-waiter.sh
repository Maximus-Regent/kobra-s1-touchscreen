#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
import os
from pathlib import Path
import signal

target = b'/home/z/kobra/scratch/perf/fx60-rga/retest.sh'
for path in Path('/proc').iterdir():
    if not path.name.isdecimal():
        continue
    try:
        args = path.joinpath('cmdline').read_bytes().split(b'\0')
        ours = any(a.endswith(b'/fx60-rga/retest.sh') or a == target for a in args) and b'slide-blend' in args
        child = args and args[0] == b'ssh' and any(
            b'/useremain/tmp/fx60-rga/retest-slide-blend' in a and b'nohup sh retest-session.sh' in a for a in args)
        if ours or child:
            os.kill(int(path.name), signal.SIGTERM)
            print(f'Stopped local fx60-rga waiter PID {path.name}')
    except (FileNotFoundError, ProcessLookupError):
        pass
PY
