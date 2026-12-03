"""Stateful, fully isolated fake Moonraker for the walkthrough (no upstream, nothing reaches a printer).

Derived from scratch/design/host/fakemoon_host.py + scratch/design/tools/r4_fixture.py, with two additions the
walkthrough needs: a websocket (the L11 app subscribes instead of polling) and plausible reactions to commands
(start/pause/resume/cancel, MMU_LOAD/UNLOAD, G28, M104/M140, M84, M220, light), so a tap has the consequence a
real owner would see.
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, parse_qsl, unquote, urlsplit

from moonwire import TEXT, WebSocket, accept_key


def tool(material, color, seconds, image=None, weight=27, layers=119):
    return {
        'estimated_time': seconds, 'filament_weight_total': weight, 'layer_count': layers,
        'filament_type': material, 'filament_colors': color.split(';'),
        'referenced_tools': list(range(len(color.split(';')))),
        'thumbnails': [{'width': 512, 'height': 512, 'relative_path': image + '.png'}] if image else [],
    }


FILES = {
    'Base plinth (top face down).gcode': tool('PLA;PLA', '0b0b0b;949aa2', 3923, 'plinth'),
    'PETG fixture for ten hours.gcode': tool('PETG', 'f5f5f5', 37380, 'petg'),
    'White ABS flex test PRINT FIRST.gcode': tool('ABS', 'f5f5f5', 12900, 'abs'),
    'Four-color PLA housing.gcode': tool('PLA;PLA;PLA;PLA', '0b0b0b;949aa2;5479e6;d4cae8', 43500, 'cover'),
    'Anycubic Paper Thread Reel Replacement Outer Ring V25.gcode': tool('PLA', '949aa2', 9360),
    'Blue PETG cover V24.gcode': tool('PETG', '5479e6', 5020, 'petg'),
    'Bed cable clip.gcode': tool('PLA', '949aa2', 630, 'abs', weight=3, layers=24),
    'Single-color base plinth.gcode': tool('PLA', '0b0b0b', 3923, 'plinth'),
}


class Printer:
    def __init__(self):
        self.lock = threading.RLock()
        self.down = False
        self.post_error = None        # message: every POST fails with it
        self.post_delay = {}          # substring of the request -> seconds before it answers
        self.react = True             # commands change state the way the firmware would
        self.posts = []
        self.files = list(FILES)
        self.light = True
        self.history = []
        self.status = {
            'webhooks': {'state': 'ready', 'state_message': 'Printer is ready'},
            'print_stats': {'state': 'standby', 'filename': '', 'print_duration': 0, 'message': '',
                            'info': {'current_layer': 0, 'total_layer': 0}},
            'virtual_sdcard': {'progress': 0}, 'display_status': {'progress': 0, 'message': ''},
            'heater_bed': {'temperature': 24, 'target': 0}, 'extruder': {'temperature': 23, 'target': 0},
            'gcode_move': {'speed_factor': 1}, 'toolhead': {'homed_axes': ''},
            'idle_timeout': {'state': 'Idle'}, 'heaters': {'available_heaters': ['extruder', 'heater_bed']},
            'mmu': {'num_gates': 4, 'gate': -1, 'filament': 'Unloaded', 'ttg_map': [0, 1, 2, 3], 'action': 'Idle',
                    'gate_status': [1, 1, 1, 0], 'gate_material': ['PETG', 'PLA', 'PLA', ''],
                    'gate_color': ['f5f5f5', '0b0b0b', 'ef9022', ''], 'reason_for_pause': ''},
            'mmu_machine': {'unit_0': {'dryer_status': 'stop'}},
        }

    # ---- driver API
    def set(self, **objects):
        with self.lock:
            for obj, fields in objects.items():
                self.status.setdefault(obj, {}).update(fields)

    def snapshot(self, objects):
        with self.lock:
            out = {}
            for obj, fields in objects.items():
                if isinstance(self.status.get(obj), dict):
                    src = self.status[obj]
                    out[obj] = json.loads(json.dumps({k: v for k, v in src.items() if not fields or k in fields}))
            return out

    def take_posts(self):
        with self.lock:
            out, self.posts = self.posts, []
            return out

    # ---- firmware-ish reactions
    def command(self, method, path, query):
        script = (query.get('script') or [''])[0]
        desc = '%s %s %s' % (method, path, script or (query.get('filename') or query.get('action') or [''])[0])
        with self.lock:
            self.posts.append(desc.strip())
            error, delays = self.post_error, dict(self.post_delay)
        for needle, seconds in delays.items():
            if needle in desc:
                time.sleep(seconds)
        if error:
            return 400, {'error': {'message': error}}
        if not self.react:
            return 200, {'result': 'ok'}
        with self.lock:
            st = self.status
            if path == '/printer/print/start':
                name = (query.get('filename') or [''])[0]
                st['print_stats'].update(state='printing', filename=name, print_duration=0, message='',
                                         info={'current_layer': 0, 'total_layer': FILES.get(name, {}).get('layer_count', 0)})
                st['virtual_sdcard']['progress'] = st['display_status']['progress'] = 0
            elif path == '/printer/print/pause':
                st['print_stats']['state'] = 'paused'
            elif path == '/printer/print/resume':
                st['print_stats']['state'] = 'printing'
            elif path == '/printer/print/cancel':
                st['print_stats']['state'] = 'cancelled'
                st['extruder']['target'] = st['heater_bed']['target'] = 0
            elif path == '/machine/device_power/device':
                self.light = (query.get('action') or [''])[0] == 'on'
            elif path.startswith('/server/files/gcodes/'):
                name = unquote(path[len('/server/files/gcodes/'):])
                if name in self.files:
                    self.files.remove(name)
            elif script.startswith('MMU_TTG_MAP'):
                st['mmu']['ttg_map'] = [int(v) for v in script.split('MAP=')[1].split(',')]
            elif script.startswith('MMU_LOAD'):
                st['mmu'].update(gate=int(script.split('GATE=')[1]), filament='Loaded')
            elif script.startswith('MMU_UNLOAD'):
                st['mmu'].update(gate=-1, filament='Unloaded')
            elif script.startswith('G28'):
                st['toolhead']['homed_axes'] = 'xyz'
            elif script.startswith('M84') or script.startswith('M18'):
                st['toolhead']['homed_axes'] = ''
            elif script.startswith('M104'):
                st['extruder']['target'] = float(script.split('S')[1])
            elif script.startswith('M140'):
                st['heater_bed']['target'] = float(script.split('S')[1])
            elif script.startswith('M220'):
                st['gcode_move']['speed_factor'] = float(script.split('S')[1]) / 100
            elif script.startswith('MMU_DRYER_START'):
                st['mmu_machine']['unit_0'] = {'dryer_status': 'drying', 'dryer_target_temp': 45, 'dryer_temp': 31,
                                               'dryer_remaining': 240}
            elif script.startswith('MMU_DRYER_STOP'):
                st['mmu_machine']['unit_0'] = {'dryer_status': 'stop'}
        return 200, {'result': 'ok'}


def serve(printer, port=0):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *args):
            pass

        def reply(self, code, data):
            payload = json.dumps(data).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            url = urlsplit(self.path)
            if printer.down:
                self.close_connection = True
                return self.reply(503, {'error': {'message': 'Fixture offline'}})
            if url.path == '/websocket':
                return self.websocket()
            if url.path == '/printer/objects/query':
                request = {name: fields.split(',') if fields else None
                           for name, fields in parse_qsl(url.query, keep_blank_values=True)}
                result = {'status': printer.snapshot(request)}
            elif url.path == '/server/files/list':
                result = [{'path': f, 'modified': 1700000000 - i, 'size': 12345} for i, f in enumerate(printer.files)]
            elif url.path == '/server/files/metadata':
                result = FILES.get(parse_qs(url.query)['filename'][0], {})
            elif url.path == '/server/history/list':
                result = {'jobs': printer.history}
            elif url.path == '/printer/info':
                result = {'software_version': '2.7.1.0', 'state': printer.status['webhooks']['state']}
            elif url.path == '/machine/update/status':
                result = {'version_info': {'rinkhals': {'version': '2026.12.1'}}}
            elif url.path == '/machine/device_power/devices':
                result = {'devices': [{'device': 'chamber_light', 'status': 'on' if printer.light else 'off'}]}
            else:
                return self.reply(404, {'error': {'message': 'Unknown fixture endpoint'}})
            self.reply(200, {'result': result})

        def do_POST(self):
            url = urlsplit(self.path)
            if printer.down:
                self.close_connection = True
                return self.reply(503, {'error': {'message': 'Fixture offline'}})
            self.reply(*printer.command(self.command, unquote(url.path), parse_qs(url.query)))

        do_DELETE = do_POST

        def websocket(self):
            key = self.headers.get('Sec-WebSocket-Key', '')
            self.close_connection = True
            self.send_response_only(101)
            self.send_header('Upgrade', 'websocket')
            self.send_header('Connection', 'Upgrade')
            self.send_header('Sec-WebSocket-Accept', accept_key(key))
            self.end_headers()
            ws = WebSocket(self.connection, client=False)
            objects, published = {}, {}
            try:
                while not printer.down:
                    frame = ws.receive(.08)
                    if frame is not None and frame[0] == TEXT:
                        rpc = json.loads(frame[1])
                        if rpc.get('method') == 'printer.objects.subscribe':
                            objects = rpc['params']['objects']
                            published = printer.snapshot(objects)
                            ws.send_json({'jsonrpc': '2.0', 'id': rpc.get('id'),
                                          'result': {'eventtime': time.monotonic(), 'status': published}})
                        else:
                            ws.send_json({'jsonrpc': '2.0', 'id': rpc.get('id'),
                                          'error': {'code': -32601, 'message': 'Method unavailable'}})
                    if objects:
                        current = printer.snapshot(objects)
                        delta = {}
                        for obj, fields in current.items():
                            before = published.get(obj, {})
                            changed = {k: v for k, v in fields.items() if k not in before or before[k] != v}
                            if changed:
                                delta[obj] = changed
                        if delta:
                            ws.send_json({'jsonrpc': '2.0', 'method': 'notify_status_update',
                                          'params': [delta, time.monotonic()]})
                            published = current
            except (OSError, ValueError):
                pass

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
