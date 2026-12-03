#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import tempfile

spec = importlib.util.spec_from_file_location('bench', 'stock-benchmark.py')
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
with tempfile.TemporaryDirectory(dir=Path.cwd()) as path:
    root = Path(path)
    bench.LOCK, bench.PROC = root / 'lock', root / 'proc'
    bench.LOCK.mkdir()
    (bench.LOCK / 'owner').write_text('stockload 1\n')
    (bench.PROC / '45').mkdir(parents=True)
    (bench.PROC / '45/comm').write_text('K3SysUi\n')
    (bench.PROC / '45/status').write_text('VmRSS: 32000 kB\n')
    state = {'deployed': True, 'stock': 'T', 't': 0, 'continued': 0}
    def switch(action):
        state['deployed'] = action == 'start'
        if state['deployed']:
            state['stock'] = 'T'
    def cont(pid, sig):
        assert pid == 45 and sig == bench.signal.SIGCONT and not state['deployed']
        state['stock'] = 'S'
        state['continued'] += 1
    bench.app_command = switch
    bench.os.kill = cont
    bench.identity = lambda _: {'state': state['stock'], 'start': 123, 'cpu_ticks': state['t']}
    bench.installed_pids = lambda: [(46, bench.APP)] if state['deployed'] else []
    bench.touch_grabbed = lambda: state['deployed']
    bench.available = lambda: 80 * 1024
    bench.standby = lambda: {'extruder': 0, 'heater_bed': 0}
    bench.frame = lambda: b'home' if state['deployed'] else b'stopped'
    bench.time.monotonic = lambda: state['t']
    bench.time.sleep = lambda dt: state.update(t=state['t'] + dt)
    with redirect_stdout(io.StringIO()) as output:
        bench.run()
    rows = [json.loads(line) for line in output.getvalue().splitlines()]
    assert state['continued'] == 1 and state['deployed'] and state['stock'] == 'T'
    assert any(row.get('final_equals_stopped') for row in rows)
    assert any(row.get('restored') for row in rows)
    assert not bench.LOCK.exists()
print('Host rehearsal passed: no repaint, no touch, restored once, released lock')
PY
