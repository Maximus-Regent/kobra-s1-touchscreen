"""Serve a fixed Files workload and swallow writes. Only idle preflight reads the printer."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.request import urlopen


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, result):
        data = json.dumps(result).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == '/touch-feel/idle':
            with urlopen('http://127.0.0.1:7125/printer/objects/query?print_stats=state', timeout=4) as response:
                self.send(json.load(response))
            return
        path = self.path.split('?', 1)[0]
        result = {
            '/printer/objects/query': {'status': {'webhooks': {'state': 'ready'},
                                                 'print_stats': {'state': 'standby'}}},
            '/server/files/list': [{'path': f'Touch sample {i}.gcode', 'modified': i, 'size': 1000}
                                   for i in range(12)],
            '/server/history/list': {'jobs': []},
            '/server/files/metadata': {},
        }
        self.send({'result': result.get(path, {})})

    def do_POST(self):
        self.send({'result': 'ok'})

    do_DELETE = do_POST


ThreadingHTTPServer(('127.0.0.1', 7199), Fixture).serve_forever()
