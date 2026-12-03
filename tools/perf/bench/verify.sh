#!/usr/bin/env bash
# Verify source syntax and the lead's app-only patch without touching the panel.
set -euo pipefail
cd "$(dirname "$0")"
work=$(mktemp -d .verify.XXXXXXXX)
trap 'rm -r -- "$work"' EXIT

make_patch() {
    diff -u --label a/main.py --label b/main.py ../baseline/main.py main.py || [[ $? == 1 ]]
    diff -u --label /dev/null --label b/perfmon.py /dev/null perfmon.py || [[ $? == 1 ]]
}

make_patch >"$work/expected.diff"
if [[ ${1:-} == --write-patch ]]; then
    cp "$work/expected.diff" PATCH.diff
fi
cmp "$work/expected.diff" PATCH.diff
cp ../baseline/main.py "$work/"
patch --batch --forward -s -p1 -d "$work" < PATCH.diff
cmp main.py "$work/main.py"
cmp perfmon.py "$work/perfmon.py"

bash -n run-track.sh
sh -n panel-run.sh
PYTHONDONTWRITEBYTECODE=1 python3 - "$work" <<'PY'
import io
import json
import os
import errno
import subprocess
import sys
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import bench_host
import fakemoon
import panel_queue
import perfmon
from bench_app import prepare
from compare import compare
from fbprobe import Framebuffer
from panel_state import check_grab
from summarize import intersects, merge_changes

for path in Path('.').glob('*.py'):
    compile(path.read_bytes(), str(path), 'exec')

os.environ.pop('KOBRA_PERF', None)
assert perfmon.install(None, None) is None

fb = Framebuffer.__new__(Framebuffer)
fb.stride = 3200
fb.memory = bytearray(800 * 480 * 4)
roi = (122, 64, 650, 294)
sparse = fb.region(roi, 10)
full = fb.region(roi, 10, full_rows=True)
assert sum(span.stop - span.start for span in sparse.spans) == 10 * 8 * 16 * 4
assert all(any(row.start <= span.start < span.stop <= row.stop for row in full.spans) for span in sparse.spans)
assert not sparse.sample()[1]
fb.memory[sparse.spans[0].start] = 1
assert sparse.sample()[1]

source_dir = Path.cwd()
os.chdir(sys.argv[1])


class App:
    def render(self, name):
        self.view = ('browse', name)

    def run(self):
        self.render('offline')
        assert not Path('app.ready').exists()
        self.render('home')
        assert Path('app.ready').is_file()
        assert App.render is original_render


original_render = App.render
os.environ['KOBRA_BENCH_RUN'] = str(Path.cwd())
prepare(App)
App().run()

guard_test = '''
import errno, os, platform, socket, subprocess, sys, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from bench_app import install_guards
install_guards(Path.cwd(), Path.cwd())
with open('owned.log', 'w') as output:
    output.write('ok')
with open('/dev/null', 'w') as output:
    output.write('subprocess output')
assert platform.architecture()[0] in ('32bit', '64bit')
checks = [lambda: urllib.request.urlopen('http://127.0.0.1:7125/printer/objects/query'),
          lambda: socket.create_connection(('192.0.2.1', 7199)),
          lambda: socket.socket().connect(('127.0.0.1', 7125)),
          lambda: socket.socket().connect_ex(('127.0.0.1', 7125)),
          lambda: Path('/tmp/kobra-ui-app.pid').write_text('unsafe'),
          lambda: os.open('/tmp/kobra-ui.log.1', os.O_WRONLY | os.O_CREAT),
          lambda: os.open('/dev/input/event0', os.O_WRONLY | os.O_CREAT),
          lambda: os.remove('/dev/null'),
          lambda: subprocess.run(['file', '-b', '/etc/passwd'], stdout=subprocess.DEVNULL),
          lambda: os.remove('/userdata/app/gk/printer_data/gcodes/example')]
for check in checks:
    try:
        check()
    except (PermissionError, urllib.error.URLError) as error:
        assert getattr(error, 'reason', error).errno == errno.EPERM, error
    else:
        raise AssertionError('unguarded operation')
try:
    with socket.create_connection(('127.0.0.1', 7199), timeout=2):
        pass
except ConnectionRefusedError:
    pass  # Reaching the kernel with no listener also proves the guard allowed it.
'''
subprocess.run([sys.executable, '-B', '-c', guard_test, str(source_dir)], check=True)

assert intersects(['100', '200', '109', '210'], (109, 210, 2, 1))
assert not intersects(['100', '200', '109', '210'], (110, 210, 2, 1))
assert merge_changes([5, 14, 50, 54, 100], 10) == [5, 50, 100]

with patch('panel_state.open', create=True, side_effect=lambda *args, **kwargs: io.BytesIO()), \
     patch('panel_state.fcntl.ioctl', side_effect=OSError(errno.EBUSY, 'busy')):
    check_grab(True)
    try:
        check_grab(False)
    except OSError as error:
        assert error.errno == errno.EBUSY
    else:
        raise AssertionError('accepted a grab surviving stop')
with patch('panel_state.open', create=True, return_value=io.BytesIO()), \
     patch('panel_state.fcntl.ioctl') as ioctl:
    try:
        check_grab(True)
    except RuntimeError:
        assert [call.args[-1] for call in ioctl.call_args_list] == [1, 0]
    else:
        raise AssertionError('accepted an ungrabbed touchscreen')

panel_queue.QUEUE = Path('panel.next')
panel_queue.LOCK = Path('panel.lock')
panel_queue.QUEUE.touch()
assert panel_queue.main('peek', 'bench') == 0
assert panel_queue.main('enqueue', 'bench') == 0
assert panel_queue.main('enqueue', 'bench') == 0
assert panel_queue.main('enqueue', 'render') == 0
assert panel_queue.main('take', 'bench') == 0
assert [line.split()[0] for line in panel_queue.QUEUE.read_text().splitlines()] == ['render']

log = SimpleNamespace(exception=lambda message: messages.append(message))
start = (source_dir / 'main.py').read_text().split("if __name__ == '__main__':", 1)[1]
start = 'if True:' + start.replace('/tmp/kobra-ui-app.pid', 'native-test.pid')
messages, launched = [], []
os.environ['KOBRA_PERF'] = '1'
with patch.dict(sys.modules, {'perfmon': None}):
    exec(start, dict(os=os, log=log, App=lambda: SimpleNamespace(run=lambda: launched.append(True))))
assert messages == ['perf hook disabled'] and launched == [True]

monitor = perfmon.Monitor(SimpleNamespace(EVENT_CODE=None, ffi=SimpleNamespace(cast=None)), Path('cap.csv'))
with patch.object(perfmon, 'MAX_BYTES', 8):
    monitor.emit('one')
    monitor.emit('overflow')
    monitor.write()
assert Path('cap.csv').read_bytes() == b'one\n' and monitor.file is None

job = Path.cwd()
arm = job / 'A'
arm.mkdir()
fields = [str(arm), 'slot', 'A', '1', str(job / 'cache-A'), '1000', '--touch', '52,126']
(job / 'sampler.request').write_bytes(b'\0'.join(map(os.fsencode, fields)) + b'\0')

def verify_request(argv, *, hosted):
    assert hosted and Path.cwd() == arm and os.environ['KOBRA_PERF'] == '1'
    assert argv == ['--uptime', '1000', '--touch', '52,126']

with patch('bench_host.scenarios.main', side_effect=verify_request), \
     patch('bench_host.sleep', side_effect=bench_host.Shutdown):
    try:
        bench_host.serve(job)
    except bench_host.Shutdown:
        pass
assert Path.cwd() == job and (arm / 'sampler.status').read_text() == '0\n'

trace = {'schema': 2, 'slot': 'slot', 'arm': 'A', 'uptime_seconds': 1000,
         'instrumented': False, 'settings': {'hz': 120}, 'cache_counts': {'before': 0, 'after_warmup': 0},
         'phases': [{'scenario': 'idle', 'action': 'home', 'roi': [0, 0, 800, 480],
                     'sample_hz': 120, 'start_ns': 1000, 'end_ns': 1000001000, 'inputs': [],
                     'motion': False, 'clk_tck': 100, 'cpu_ticks': 1, 'sampler_ns': 0,
                     'system_ticks': [1, 1, 1, 7, 0, 0, 0, 0], 'competitor_ticks': {},
                     'sample_gaps_ns': [], 'changes': []}]}
other = job / 'B'
other.mkdir()
(arm / 'external.json').write_text(json.dumps(trace))
(other / 'external.json').write_text(json.dumps(dict(trace, arm='B')))
assert any('System idle (%) | 70.0 | 70.0' in line for line in compare(arm, other))
(other / 'external.json').write_text(json.dumps(dict(trace, arm='B', settings={'hz': 60})))
try:
    list(compare(arm, other))
except ValueError as error:
    assert 'sampler settings' in str(error)
else:
    raise AssertionError('compared mismatched settings')

Path('fake.json').write_text('{"status": {"print_stats": {"state": "printing"}}}')
upstream_reads = []


class Backend:
    def open(self, url, *, timeout):
        upstream_reads.append(url)
        return io.BytesIO(b'{"result":{"status":{"print_stats":{"state":"standby","filename":"test"}}}}')


fakemoon.opener = Backend()
with fakemoon.ThreadingHTTPServer(('127.0.0.1', 0), fakemoon.FakeMoonraker) as server:
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'
    try:
        query = '/printer/objects/query?print_stats'
        with urlopen(base + query, timeout=2) as response:
            state = json.load(response)['result']['status']['print_stats']
            assert state == {'state': 'printing', 'filename': 'test'}
        for method, path in [('POST', '/printer/gcode/script'), ('DELETE', '/server/files/gcodes/test')]:
            with urlopen(Request(base + path, method=method), timeout=2) as response:
                assert json.load(response) == {'result': 'ok'}
        try:
            urlopen(base + '/printer/gcode/script', timeout=2)
        except HTTPError as error:
            assert error.code == 404
        else:
            raise AssertionError('proxy accepted a GET outside the allowlist')
        assert upstream_reads == [fakemoon.REAL + query]
        assert Path('fake-posts.log').read_text().splitlines() == [
            'POST /printer/gcode/script', 'DELETE /server/files/gcodes/test',
        ]
    finally:
        server.shutdown()
        thread.join()
PY
python3 -B scenarios.py --validate --touch 52,126 --roi 122,64,650,294 --seconds 3
python3 -B scenarios.py --validate --touch 400,380 --end 400,160 --hold-ms 550
echo 'WSL syntax, app-only patch, hook fallback/cap, grab/queue gates, framebuffer sampling and fake-Moonraker isolation checks passed.'
