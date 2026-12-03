"""Exercise real Controls callbacks against a loopback-only fake Moonraker."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
os.environ['KOBRA_LVGL_STOCK'] = '1'

import main
import moon


class FakeMoonraker(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def respond(self, result):
        body = json.dumps({'result': result}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        assert urlsplit(self.path).path == '/printer/objects/query', self.path
        self.respond({'status': {'print_stats': {'state': self.server.print_state,
                                                  'message': self.server.pause_reason},
                                 'mmu': {'gate': self.server.gate, 'gate_status': self.server.gates,
                                         'reason_for_pause': self.server.pause_reason},
                                 'extruder': {'temperature': 205, 'target': 205},
                                 'toolhead': {'homed_axes': 'xyz'}}})

    def do_POST(self):
        request = urlsplit(self.path)
        assert request.path == '/printer/gcode/script', self.path
        script = parse_qs(request.query)['script'][0]
        self.server.scripts.append(script)
        if script.startswith('MMU_LOAD GATE='):
            self.server.gate = int(script.split('=')[1])
        elif script == 'MMU_UNLOAD':
            self.server.gate = -1
        self.respond('ok')


def wait(predicate):
    until = time.monotonic() + 2
    while not predicate():
        assert time.monotonic() < until, 'Fake Moonraker did not receive the expected ready-state command'
        time.sleep(.01)


def test(server):
    app = main.App.__new__(main.App)
    app.moon = moon.Moon(defer_background=True)
    app.update_priority = lambda **_: None
    app._state = None
    controls = {}
    sent = []
    send = app.moon.send

    def capture_button(_parent, _x, _y, _w, _h, label, *_args, cb=None, **_kwargs):
        controls.setdefault(label, cb)

    def tracked_send(kind, **params):
        sent.append((kind, params))
        send(kind, **params)

    app.moon.send = tracked_send
    with patch.object(main, 'button', capture_button), patch.object(main, 'text'):
        app.controls_move(None, 680, False, False, 'xyz')
    home, motors, jog = [controls[name] for name in ('Home all', 'Motors off', '+1')]
    for state in ('printing', 'paused', 'standby'):
        server.print_state = state
        app._state = app.moon._query({'print_stats': ['state'], 'toolhead': ['homed_axes']})
        if state == 'standby':
            app.moon.busy['move'] = 'Homing'
        for action in (home, motors, jog):
            action()
        assert not sent and not server.scripts, f'{state} leaked a motion command to the queue'
    app.moon.busy.clear()
    home()
    wait(lambda: server.scripts == ['G28'] and 'move' not in app.moon.busy)
    motors()
    wait(lambda: server.scripts == ['G28', 'M84'])
    jog()
    wait(lambda: server.scripts == ['G28', 'M84', 'G91', 'G1 X1 F6000', 'G90'])
    assert len(sent) == 3
    print('PASS: G28, M84 and jog refused while printing, paused or busy; ready callbacks sent only to the fake')


def test_filament(server):
    app = main.App.__new__(main.App)
    app.moon = moon.Moon(defer_background=True)
    app._state = None
    app.targets = {}
    app.pending_kind = lambda: None
    app.update_priority = lambda **_: None
    app.render = lambda: None
    app.heat_progress = {}
    sent = []
    send = app.moon.send

    def tracked_send(kind, **params):
        sent.append((kind, params))
        send(kind, **params)

    app.moon.send = tracked_send
    server.scripts.clear()

    def publish(state, reason, gate=1, gates=None):
        server.print_state, server.pause_reason, server.gate = state, reason, gate
        server.gates = [1, 1, 1, 0] if gates is None else gates
        rows = app.moon._query({'print_stats': None, 'mmu': None, 'extruder': None})
        app.moon.state = dict(rows, online=True)

    for state, reason in (('printing', 'Runout on slot 2'), ('paused', 'Paused on the screen')):
        publish(state, reason)
        app.filament_op(1)
        app.filament_op(None)
        assert not sent and not server.scripts, f'{state} {reason} leaked a filament job'

    publish('paused', 'Runout on slot 2', gate=0)
    app.filament_op(0)
    app.filament_op(None)
    publish('paused', 'Runout on slot 2', gate=1, gates=[1, 0, 1, 0])
    app.filament_op(1)
    assert not sent and not server.scripts, 'Wrong-slot, unload-target or empty-slot guard failed'

    publish('paused', 'Runout on slot 2', gate=1)
    app.filament_op(None)
    wait(lambda: server.scripts == ['MMU_UNLOAD'] and 'filament' not in app.moon.busy)
    publish('paused', 'Runout on slot 2', gate=-1)
    app.filament_op(1)
    wait(lambda: server.scripts == ['MMU_UNLOAD', 'MMU_LOAD GATE=1'] and 'filament' not in app.moon.busy)
    assert all(kind == 'filament' and params['recovering'] and not params['cool'] for kind, params in sent)
    assert len(sent) == 2

    # A queued recovery action has to pass the backend's fresh state check too.
    server.print_state = 'printing'
    for gate in (1, None):
        try:
            app.moon._filament(gate, cool=False, recovering=True)
        except moon.MoonError as error:
            assert 'locked' in str(error)
        else:
            raise AssertionError('Worker accepted a stale paused-runout command')
    assert server.scripts == ['MMU_UNLOAD', 'MMU_LOAD GATE=1']
    print('PASS: printing, ordinary pause and wrong slots refused; matched paused-runout recovery used only the fake')


def test_deferred_render():
    read_fd, write_fd = os.pipe2(os.O_NONBLOCK)
    app = main.App.__new__(main.App)
    calls = []

    def remember(event):
        return lambda: calls.append(event)

    def render():
        raise ValueError('Injected deferred render failure')

    def lv_tick():
        calls.append('LVGL tick')
        main._stop_requested = True
        return 0

    app.display_pipeline = SimpleNamespace(service=lambda: False, resume_flushes=remember('resumed'),
                                          close=remember('closed'))
    app.ui_wake = SimpleNamespace(write_fd=write_fd)
    app.ui_priority = SimpleNamespace(service=lambda: None, close=lambda: None)
    app.snapshots = SimpleNamespace(advance=lambda: None, waiting=True, backend=None)
    app.pointer = SimpleNamespace(close=lambda: None)
    app.touching = lambda: False
    app._wake_pending = False
    app.memory_budget = None
    app.rail_target = main.BROWSE_VIEWS['files']
    app.render = render
    app.request_update = remember('update requested')
    app.backlight = lambda _: None
    try:
        with patch.object(main.lv, 'timer_handler', lv_tick), patch.object(main, '_stop_requested', False):
            app.run()
    finally:
        os.close(read_fd)
        os.close(write_fd)
    assert calls == ['resumed', 'update requested', 'LVGL tick', 'closed'], calls
    assert app.rail_target is None and not app.snapshots.waiting
    print('PASS: deferred render failure resumes flushing, requests an update and continues LVGL')


def test_snapshot_minute():
    app = main.App.__new__(main.App)
    app.moon = SimpleNamespace(light=True)
    app.dry_started = (10, 6)
    home = SimpleNamespace(key=main.BROWSE_VIEWS['home'])
    filament = SimpleNamespace(key=main.BROWSE_VIEWS['filament'])
    with patch.object(main.time, 'time', return_value=70):
        home_before, dryer_before = app.snapshot_stamp(home), app.snapshot_stamp(filament)
    with patch.object(main.time, 'time', return_value=130):
        assert app.snapshot_stamp(home) == home_before
        assert app.snapshot_stamp(filament) != dryer_before
    print('PASS: wall-clock minute leaves the Home stamp stable; the dryer countdown still invalidates')


if __name__ == '__main__':
    test_deferred_render()
    test_snapshot_minute()
    assert moon.BASE == 'http://127.0.0.1:7199'
    with ThreadingHTTPServer(('127.0.0.1', 7199), FakeMoonraker) as server:
        server.scripts = []
        server.pause_reason = ''
        server.gate = -1
        server.gates = [1, 1, 1, 0]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            test(server)
            if '--filament' in sys.argv[2:]:
                test_filament(server)
        finally:
            server.shutdown()
            thread.join()
