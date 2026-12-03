"""Dry-run the complete panel orchestration on the host with delayed readiness."""

from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
from unittest.mock import patch


TRACK = Path(__file__).resolve().parent
SCRATCH = TRACK.parents[1]
sys.path.insert(0, str(SCRATCH / 'perf' / 'bench'))
import panel


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path == '/server/info':
            result = {'websocket_count': 0, 'klippy_state': 'ready'}
        elif self.path.startswith('/printer/objects/query'):
            result = {'status': {'print_stats': {'state': 'standby'}}}
        else:
            self.send_error(404)
            return
        body = json.dumps({'result': result}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def reserve_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def exercise(directory, backend, ready_timeout):
    directory.mkdir()
    runtime = directory / 'runtime'
    lock = directory / 'panel.lock'
    runtime.mkdir()
    lock.mkdir()
    owner = f'moonclient {int(time.time())}'
    (lock / 'owner').write_text(owner)
    (directory / 'fakemoon.py').write_text(
        f'import runpy, sys, time\nsys.path.insert(0, {str(SCRATCH)!r})\n'
        f'time.sleep(1.6)\nrunpy.run_path({str(SCRATCH / "fakemoon.py")!r}, run_name="__main__")\n')
    for label in ('old', 'new'):
        app = directory / label
        app.mkdir()
        (app / 'main.py').write_text(
            'import json, os, time, urllib.request\nfrom pathlib import Path\n'
            f'path = Path({str(runtime / "app.log")!r})\n'
            'time.sleep(.18)\n'
            'last = None\n'
            'while True:\n'
            "    url = os.environ['KOBRA_MOONRAKER'] + '/printer/objects/query?print_stats=state'\n"
            '    with urllib.request.urlopen(url, timeout=1) as response:\n'
            "        state = json.load(response)['result']['status']['print_stats']['state']\n"
            "    view = 'print' if state == 'printing' else 'home'\n"
            '    if view != last:\n'
            "        with path.open('a') as log:\n"
            "            log.write(f'moonclient-view {view}\\n')\n"
            '        last = view\n'
            '    time.sleep(.04)\n'
        )

    port = reserve_port()
    old_cwd = Path.cwd()
    transitions = []
    ready_at = 0
    running = True

    def command(args, **_):
        nonlocal running, ready_at
        transitions.append(args[-1])
        running = args[-1] == 'start'
        ready_at = time.monotonic() + .3 if running else float('inf')

    def normal(stock):
        assert stock == 111
        if not running or time.monotonic() < ready_at:
            raise RuntimeError('The test deployed app is still starting')
        return 222

    def stopped(stock):
        assert stock == 111 and not running

    log = StringIO()
    os.chdir(directory)
    try:
        with (
            patch.multiple(panel, HERE=directory, RUNTIME=runtime, LOCK=lock,
                           REAL=backend, BASE=f'http://127.0.0.1:{port}', READY_TIMEOUT=ready_timeout,
                           SAMPLE_PERIOD=.012, SETTLE_SECONDS=.045, CACHE_SETTLE_SECONDS=.045,
                           services=lambda: {'moon': os.getpid(), 'gklib': os.getpid()}),
            patch.multiple(panel.panel_state, normal=normal, stopped=stopped, stock_paused=lambda _: None,
                           check_openers=lambda *_: None),
            patch.object(panel.subprocess, 'run', command),
            patch.object(sys, 'argv', ['panel.py', '111', owner]),
            patch.dict(os.environ, {'KOBRA_FAKE_PORT': str(port), 'KOBRA_FAKE_REAL': backend}),
            redirect_stdout(log),
        ):
            try:
                panel.main()
            except RuntimeError as error:
                assert ready_timeout < 1 and 'Timed out waiting for fake Moonraker' in str(error), str(error)
            else:
                assert ready_timeout >= 1
    finally:
        os.chdir(old_cwd)
    assert not lock.exists()
    assert transitions == ['stop', 'start']
    rows = [json.loads(line) for line in log.getvalue().splitlines()]
    assert rows[-1] == {'restored': 222}
    arms = [row['arm'] for row in rows if 'counts' in row]
    if ready_timeout >= 1:
        assert arms == ['old-home', 'cached-status', 'cached-all', 'old-home-repeat',
                        'new-home', 'new-print', 'old-print']
        assert sum('ticks' in row for row in rows) == 7 * 31
    else:
        assert not arms


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Backend)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as temp:
            endpoint = f'http://127.0.0.1:{server.server_port}'
            exercise(Path(temp) / 'success', endpoint, 6)
            exercise(Path(temp) / 'timeout', endpoint, .7)
    finally:
        server.shutdown()
        server.server_close()
    print('Full panel runner passed delayed fake/app startup, all seven arms, timeout and restore')


if __name__ == '__main__':
    main()
