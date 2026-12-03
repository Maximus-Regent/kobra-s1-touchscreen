"""Synthetic and write-isolated Moonraker fixture for the paired run."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import time
from urllib.request import urlopen
from urllib.parse import urlsplit


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/bench-ready':
            self.reply(200, {'ready': 'instant-nav', 'pid': os.getpid()})
            return
        if path == '/bench-real-state':
            url = 'http://127.0.0.1:7125/printer/objects/query?print_stats=state'
            with urlopen(url, timeout=4) as response:
                self.reply(200, json.load(response))
            return
        temp = Path('/tmp/instant-nav/temperature')
        nozzle = int(temp.read_text()) if temp.exists() else 24
        responses = {
            '/printer/objects/query': {'status': {
                'webhooks': {'state': 'ready'},
                'print_stats': {'state': 'standby', 'filename': ''},
                'extruder': {'temperature': nozzle, 'target': 0},
                'heater_bed': {'temperature': 23, 'target': 0},
                'mmu': {'num_gates': 4, 'gate': 0,
                        'gate_color': ['#ededee', '#394cb7', '#4f8064', '#000000'],
                        'gate_material': ['PLA', 'PETG', 'PLA', ''], 'gate_status': [1, 1, 1, 0]},
            }},
            '/server/files/list': [
                {'path': f'Fixture plate {i:02d}.gcode', 'modified': 1764600000 + i * 120, 'size': 16384}
                for i in range(8)
            ],
            '/server/files/metadata': {
                'estimated_time': 3600, 'filament_weight_total': 24.8, 'layer_count': 64,
                'filament_type': 'PLA', 'filament_colour': '#ededee',
            },
            '/server/history/list': {'jobs': []},
            '/machine/device_power/devices': {'devices': []},
        }
        if path in responses:
            self.reply(200, {'result': responses[path]})
        else:
            self.reply(404, {'error': 'Unknown fixture endpoint'})

    def do_POST(self):
        self.reply(405, {'error': 'Writes are disabled'})

    do_DELETE = do_POST


time.sleep(float(os.environ.get('INSTANT_NAV_FIXTURE_DELAY', 0)))
ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('INSTANT_NAV_FIXTURE_PORT', 7199))), Fixture).serve_forever()
