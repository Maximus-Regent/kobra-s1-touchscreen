#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 kobra)
remote=/useremain/tmp/integ/import-check
mkdir -p evidence
"${ssh_cmd[@]}" "test ! -L /useremain/tmp/integ && mkdir -p /useremain/tmp/integ && mkdir '$remote'"
trap '"${ssh_cmd[@]}" "rm -r -- $remote"' EXIT
tar -cf - -C app main.py moon.py ui_motion.py perfmon.py queued_pointer.py | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
tar -cf - -C ../perf/lvglbuild artifacts/tuned/lvgl | "${ssh_cmd[@]}" "tar -xf - -C '$remote'"
"${ssh_cmd[@]}" "cd '$remote' && python -B -" <<'PY' | tee evidence/arm.log
import os
import pathlib
import subprocess
import sys

print(os.uname().machine, sys.version.split()[0], flush=True)
for path in sorted(pathlib.Path('.').glob('*.py')):
    compile(path.read_bytes(), str(path), 'exec')
    print(f'Syntax OK: {path.name}', flush=True)

check = """
import logging.handlers
import os
from pathlib import Path

logging.handlers.RotatingFileHandler = lambda *_a, **_kw: logging.NullHandler()
import main, moon, ui_motion, perfmon, queued_pointer

module = Path(main.lv.__file__).resolve()
using_private = Path.cwd() in module.parents
start_tuned = os.environ['EXPECT_TUNED'] == '1'
assert using_private == start_tuned, module
assert moon.BASE == 'http://127.0.0.1:7199'
print(f'Import OK: {module}')
"""
for stock in ('1', '0'):
    free = next(line for line in pathlib.Path('/proc/meminfo').read_text().splitlines()
                if line.startswith('MemAvailable:'))
    assert int(free.split()[1]) >= 73728, free
    env = dict(os.environ, KOBRA_LVGL_STOCK=stock, EXPECT_TUNED=str(int(stock == '0')),
               KOBRA_MOONRAKER='http://127.0.0.1:7199')
    subprocess.run([sys.executable, '-B', '-c', check], env=env, check=True)
PY
