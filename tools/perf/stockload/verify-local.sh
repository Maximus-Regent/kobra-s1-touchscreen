#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import ast
import runpy
import subprocess
import tempfile
import time
from pathlib import Path

for path in Path.cwd().glob('*.py'):
    ast.parse(path.read_bytes(), filename=str(path))
print('Python syntax OK')

client = runpy.run_path('moon.py')['Moon']
moon = client.__new__(client)
moon.state = {'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
              'extruder': {'temperature': 28, 'target': 0}, 'heater_bed': {'temperature': 29, 'target': 0}}
moon._fails = 0
moon.busy = {}
moon._fast_poll_until = 0
assert moon._poll_interval() == 2
for changes in ({'print_stats': {'state': 'printing'}}, {'print_stats': {'state': 'paused'}},
                {'webhooks': {'state': 'shutdown'}}, {'heater_bed': {'target': 60}},
                {'extruder': {'target': 0, 'temperature': 70}},
                {'mmu_machine': {'unit_0': {'dryer_status': 'running'}}}):
    state = moon.state
    moon.state = dict(state, **changes)
    assert moon._poll_interval() == 1, changes
    moon.state = state
moon._fails = 1
assert moon._poll_interval() == 1
moon._fails = 0
moon.busy = {'dryer': 'busy'}
assert moon._poll_interval() == 1
moon.busy.clear()
moon._fast_poll_until = time.monotonic() + 10
assert moon._poll_interval() == 1
print('Idle cadence, active/fault cadence, and recovery checks OK')

import runner

runner.idle_state = lambda: 'standby'
runner.guard = lambda: None
with tempfile.TemporaryDirectory(dir=Path.cwd()) as test_home:
    runner.ROOT = Path(test_home)
    child = subprocess.Popen(['sleep', '20'])
    path = '/proc/%d/stat' % child.pid
    try:
        try:
            with runner.paused([child.pid], resume_after=3):
                assert runner.until(lambda: runner.stat(path)['state'] == 'T', 1)
                raise InterruptedError('simulated abort')
        except InterruptedError:
            pass
        assert runner.until(lambda: runner.stat(path)['state'] != 'T', 1)
        with runner.paused([child.pid], resume_after=1):
            assert runner.until(lambda: runner.stat(path)['state'] == 'T', 1)
            assert runner.until(lambda: runner.stat(path)['state'] != 'T', 3)
    finally:
        child.terminate()
        child.wait()
print('Direct and timed service resume checks OK')
PY
for script in *.sh; do bash -n "$script"; done
sh -n kobra-ui.sh
echo 'Shell syntax OK'
