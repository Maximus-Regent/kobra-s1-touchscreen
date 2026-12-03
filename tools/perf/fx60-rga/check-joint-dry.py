"""Host stand-ins for the joint runner's proxy and panel I/O boundaries."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time


dry = Path(os.environ['FX60_DRY_ROOT'])
runtime = dry / 'tmp/fx60-rga'
deployed = dry / 'deployed'


def fake_app(trace_path, effect):
    assert not (deployed / 'running').exists()
    assert (dry / 'proxy-ready').exists()
    trace = Path(trace_path).open('w', buffering=1)
    evdev = dry / 'evdev'
    slots = 22 if effect == 'slide' else 17
    seq = 0

    def emit(event, **fields):
        print(json.dumps(dict(event=event, ns=time.monotonic_ns(), **fields)), file=trace)

    time.sleep(.22)
    (runtime / 'app.pid').write_text(str(os.getpid()))
    time.sleep(.46)
    emit('ready', frame_ns=time.monotonic_ns(), fb=70, sequence=0, nice=0, pages=3)
    time.sleep(.22)
    emit('warm')
    size = 0
    run = 0
    active = None
    next_tab = None
    while True:
        data = evdev.read_bytes() if evdev.exists() else b''
        for row in data[size:].splitlines():
            down, x, y = json.loads(row)
            if down:
                emit('contact', x=x, y=y)
                if active is not None:
                    active['cut'] = True
            else:
                next_tab = 'home' if y < 100 else 'files'
                emit('nav', tab=next_tab)
        size = len(data)
        if active is not None and time.monotonic() >= active['end']:
            count = 2 if active['cut'] else slots
            seq += count
            last = time.monotonic_ns()
            frames = [dict(slot=i + 1, fb=70 + i % 3, sequence=seq - count + i + 1,
                           timestamp_ns=active['begin'] if i == 0 else last - (count - 1 - i) * 1000)
                      for i in range(count)]
            emit('complete', run=run, tab=active['tab'], begin_ns=active['begin'],
                 cpu_ns=2300000, frames=frames, planned=slots)
            emit('settled', run=run)
            active = None
        if next_tab is not None and active is None:
            run += 1
            begin = time.monotonic_ns()
            active = dict(begin=begin, end=time.monotonic() + .125, tab=next_tab, cut=False)
            emit('start', run=run, tab=next_tab, begin_ns=begin, prep_ns=123456)
            emit('view', tab=next_tab)
            emit('first', run=run, tab=next_tab, frame=dict(sequence=seq + 1, timestamp_ns=time.monotonic_ns()))
            next_tab = None
        time.sleep(.003)


def dry_session(path, owner):
    source = Path(path)
    sys.path.insert(0, str(source.parent))
    spec = importlib.util.spec_from_file_location('joint_session', source)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    runner.RUNTIME = runtime
    runner.DEPLOYED = deployed
    runner.LOCK = dry / 'tmp/panel.lock/owner'
    runner.DEVICE = dry / 'evdev'
    runner.FAKE = f'http://127.0.0.1:{os.environ["FX60_DRY_PORT"]}'
    delayed_until = time.monotonic() + 4.2
    runner.idle = lambda: None
    runner.available = lambda: 92 * 1024
    runner.kernel = lambda: 'Dry-run kernel, no faults\n'

    class Guard:
        stock, camera, minimum = 1, 2, 92 * 1024

        def check(self):
            pass

    class SlowProxy(runner.fixture.Handler):
        def do_GET(self):
            if self.path != '/bench-ready':
                self.send_error(404)
            elif time.monotonic() < delayed_until:
                self.send_error(503)
            else:
                (dry / 'proxy-ready').touch()
                super().do_GET()

    class Http(runner.ThreadingHTTPServer):
        def __init__(self, addr, handler):
            super().__init__((addr[0], int(os.environ['FX60_DRY_PORT'])), handler)

    def normal(stock):
        if not (deployed / 'running').is_file():
            raise RuntimeError('Fake deployed app stopped')
        return 42

    def stopped(stock):
        assert not (deployed / 'running').exists()

    def openers(stock, child):
        assert int((runtime / 'app.pid').read_text()) == child
        label = sorted(runner.ROOT.glob('*.trace.log'), key=lambda p: p.stat().st_mtime)[-1]
        events = [json.loads(line)['event'] for line in label.read_text().splitlines()]
        assert events[:2] == ['ready', 'warm']
        stopped(stock)

    def record_touch(fd, x, y, down, tracking):
        assert (dry / 'proxy-ready').is_file()
        fd.write(json.dumps([down, x, y]).encode() + b'\n')

    runner.Guard = Guard
    runner.fixture.Handler = SlowProxy
    runner.ThreadingHTTPServer = Http
    runner.panel.normal, runner.panel.stopped, runner.panel.check_openers = normal, stopped, openers
    runner.touch = record_touch
    before = time.monotonic()
    runner.main(owner)
    assert time.monotonic() - before >= 4.0


if __name__ == '__main__':
    if sys.argv[1] == 'app':
        fake_app(sys.argv[2], sys.argv[3])
    else:
        dry_session(sys.argv[1], sys.argv[2])
