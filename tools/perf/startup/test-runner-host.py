#!/usr/bin/env python3
"""Exercise the printer runner's lifecycle with a slow local proxy and fake panel."""
from contextlib import nullcontext
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


track = Path(__file__).resolve().parent
sys.path.insert(0, str(track.parent / 'bench'))
spec = importlib.util.spec_from_file_location('panel_cold', track / 'panel-cold.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

with tempfile.TemporaryDirectory(prefix='startup-runner-') as directory:
    root = Path(directory)
    runner.ROOT = root / 'job'
    runner.ROOT.mkdir()
    runner.DEPLOYED = root / 'normal'
    runner.DEPLOYED.mkdir()
    runner.LOCK = root / 'panel.lock'
    runner.LOCK.mkdir()
    runner.DEPLOYED_READY_PID = root / 'deployed.pid'
    (runner.LOCK / 'owner').write_text(f'startup {int(time.time())}\n')

    with socket.socket() as finder:
        finder.bind(('127.0.0.1', 0))
        runner.PROXY_PORT = finder.getsockname()[1]
    (runner.ROOT / 'fakemoon.py').write_text(f'''
from http.server import BaseHTTPRequestHandler, HTTPServer
import time

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == '/_startup_ready' else 404)
        self.end_headers()

time.sleep(1.25)
HTTPServer(('127.0.0.1', {runner.PROXY_PORT}), Handler).serve_forever()
''')
    steps = []

    def start_proxy(argv, **kwargs):
        assert argv[-1] == 'fakemoon.py'
        return subprocess.Popen([sys.executable, argv[-1]], **kwargs)

    def service(argv, cwd, **_):
        assert cwd == runner.DEPLOYED
        steps.append(argv[-1])
        if argv[-1] == 'start':
            runner.DEPLOYED_READY_PID.touch()

    def scan(_fb, stock, arm, trial, _probe, profile):
        assert stock == 12 and steps[0] == 'stop'
        steps.append((arm, trial, profile))

    runner.subprocess = SimpleNamespace(Popen=start_proxy, run=service, TimeoutExpired=subprocess.TimeoutExpired)
    runner.available_kib = lambda: 98_304
    runner.find_stock = lambda: 12
    runner.stock_paused = runner.stopped = lambda _pid: None
    runner.normal = lambda _pid: 77
    runner.Framebuffer = nullcontext
    runner.measure = scan
    os.chdir(runner.ROOT)
    start = time.monotonic()
    runner.run()
    assert time.monotonic() - start >= 1.25
    assert steps[0] == 'stop' and steps[-1] == 'start'
    assert len(steps) == 52 and ('candidate', 24, False) in steps
    assert not runner.LOCK.exists()
    os.chdir(track)
print('PASS local dispatch waits for slow :7199 equivalent, interleaves trials, restores, and releases its lock')
