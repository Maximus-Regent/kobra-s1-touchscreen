"""Test proxy for this panel session. Only known GET endpoints go upstream."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen


READ_ENDPOINTS = {'/printer/objects/query', '/server/files/list', '/server/files/metadata',
                  '/server/history/list', '/machine/device_power/devices'}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def json(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/test-ready':
            self.json(200, {'ready': True})
            return
        if path not in READ_ENDPOINTS:
            self.json(404, {'error': {'message': 'Unknown test read endpoint'}})
            return
        try:
            with urlopen('http://127.0.0.1:7125' + self.path, timeout=6) as reply:
                data = json.load(reply)
        except HTTPError as exc:
            self.json(exc.code, json.load(exc))
            return
        try:
            overlay = json.loads(Path('fake.json').read_text())
        except FileNotFoundError:
            overlay = {}
        if path == '/printer/objects/query':
            status = data['result']['status']
            for key, values in overlay.get('status', {}).items():
                if key in status:
                    status[key] = {**status[key], **values}
        elif path == '/machine/device_power/devices' and 'light' in overlay:
            for device in data['result']['devices']:
                if device['device'] == 'chamber_light':
                    device['status'] = overlay['light']
        self.json(200, data)

    def do_POST(self):
        result = Path(os.environ.get('KOBRA_RESULTS', '.')) / 'fake-posts.log'
        with result.open('a') as log:
            log.write(f'{self.command} {self.path}\n')
        self.json(200, {'result': 'ok'})

    do_DELETE = do_POST


def server():
    return ThreadingHTTPServer(('127.0.0.1', 7199), Handler)


if __name__ == '__main__':
    with server() as proxy:
        proxy.serve_forever()
