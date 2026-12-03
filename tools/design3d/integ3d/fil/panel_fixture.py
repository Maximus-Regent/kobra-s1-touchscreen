"""Isolated :7199 fixture and deliberate slow-start dry-run substitutes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from time import monotonic, monotonic_ns, sleep
from urllib.parse import urlsplit
from urllib.request import urlopen


def write(path, data):
    temp = path.with_suffix('.next')
    temp.write_text(json.dumps(data))
    temp.replace(path)


def read(path, default=None):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return default


def pace_until(deadline):
    while (left := deadline - monotonic()) > 0:
        sleep(min(.05, left))


def serve(root, port, bind_delay):
    from fakemoon_ws import FakeSocket

    if os.environ.get('PANEL_DRY_FAIL') == 'proxy':
        pace_until(monotonic() + 60)
    if bind_delay:
        pace_until(monotonic() + bind_delay)

    class Server(ThreadingHTTPServer):
        allow_reuse_address = True

    def status():
        colour = read(root / 'colour.json', 'f2f2ee')
        return {'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
                'extruder': {'temperature': 0, 'target': 0}, 'heater_bed': {'temperature': 0, 'target': 0},
                'mmu': {'num_gates': 4, 'gate': -1, 'gate_color': [colour, '9ea6b4', '212721', '000000'],
                        'gate_material': ['PETG', 'PLA', 'PLA', '?'], 'gate_status': [1, 1, 1, 0]}}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send_json(self, result, status=200):
            data = json.dumps({'result': result}).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == '/bench-ready':
                self.send_json({'pid': os.getpid()})
            elif path == '/printer/objects/query':
                self.send_json({'status': status()})
            elif path == '/websocket':
                FakeSocket(self, base=None, config=lambda: {'status': status()}, replay=dict).serve()
            elif path == '/server/files/list':
                self.send_json([])
            elif path == '/server/files/metadata':
                self.send_json({})
            elif path == '/server/history/list':
                self.send_json({'jobs': []})
            elif path == '/machine/device_power/devices':
                self.send_json({'devices': []})
            else:
                self.send_json({}, 404)

        def do_POST(self):
            # An accidental button activation is recorded and rejected locally.
            with (root / 'unexpected-writes.log').open('a') as log:
                print(self.command, urlsplit(self.path).path, file=log)
            self.send_json({}, 405)

        do_DELETE = do_POST

    Server(('127.0.0.1', port), Handler).serve_forever()


def check_client(root):
    from moon import Moon

    moon = Moon()
    for colour in ('f2f2ee', '0086d6', 'f2f2ee'):
        write(root / 'colour.json', colour)
        deadline = monotonic() + 3
        while monotonic() < deadline:
            state = moon.state
            if state.get('online') and not state.get('stale') and state.get('mmu', {}).get('gate_color', [None])[0] == colour:
                print(f'L8 Moon client received {colour}', flush=True)
                break
            sleep(.05)
        else:
            raise RuntimeError(f'L8 Moon client did not receive synthetic colour {colour}')


def dry_app(root, pid_path, arm, port):
    fail = os.environ.get('PANEL_DRY_FAIL')
    if fail == 'pid':
        pace_until(monotonic() + 60)
    pace_until(monotonic() + .22)
    pid_path.write_text(str(os.getpid()))
    if fail == 'scanout':
        pace_until(monotonic() + 60)
    pace_until(monotonic() + .24)
    with urlopen(f'http://127.0.0.1:{port}/printer/objects/query', timeout=.2) as result:
        assert json.load(result)['result']['status']['mmu']['gate_color'][0] == 'f2f2ee'
    view, slot, serial, acknowledged = 'home', 0, None, None
    colour, seen_colour = None, None

    def frame():
        scene = view
        if view == 'filament':
            scene = 'blue' if colour == '0086d6' and arm == 'candidate' else f'fil{slot + 1}'
        write(root / 'scanout.json', {'id': monotonic_ns(), 'scene': scene})

    frame()
    while True:
        colour = read(root / 'colour.json', 'f2f2ee')
        if colour != seen_colour:
            write(root / 'app-state.json', dict(view=view, slot=slot, prebuilt=True, ready=True, snapshot_colour=colour))
            seen_colour = colour
        request = read(root / 'snapshot-request.json', {})
        token = request.get('token')
        if token is not None and token != acknowledged and view == request['origin'] and colour == request['colour']:
            acknowledged = token
            write(root / 'snapshot-ack.json', dict(token=token, colour=colour))
        event = read(root / 'touch.json')
        if event and event['serial'] != serial:
            serial = event['serial']
            x, y = event['x'], event['y']
            if not event['down']:
                if x == 50 and y in (42, 122, 202):
                    view = {42: 'home', 122: 'filament', 202: 'files'}[y]
                elif view == 'filament' and (x, y) in ((610, 174), (190, 218), (364, 153), (190, 153)):
                    slot = int((x, y) in ((610, 174), (364, 153)))
                else:
                    raise AssertionError(f'unrecognised dry-run gesture {x}, {y} on {view}')
                frame()
                write(root / 'app-state.json', dict(view=view, slot=slot, prebuilt=True, ready=True, snapshot_colour=colour))
        sleep(.006)  # poll for simulated device events


if __name__ == '__main__':
    mode, root, *args = sys.argv[1:]
    if mode == 'proxy':
        serve(Path(root), int(args[0]), float(args[1]))
    elif mode == 'check-client':
        check_client(Path(root))
    elif mode == 'dry-app':
        dry_app(Path(root), Path(args[0]), args[1], int(args[2]))
    else:
        raise SystemExit('unknown fixture mode')
