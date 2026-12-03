"""Local fake API. Only explicit GET routes reach real Moonraker."""
import json
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path('/tmp/stockload')
REAL = 'http://127.0.0.1:7125'
READS = {'/printer/objects/query', '/machine/device_power/devices', '/server/files/list',
         '/server/files/metadata', '/server/history/list'}
last = {}
mode = 'forward'
counts = {}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body):
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global mode
        if self.path == '/stockload-counts':
            self.reply(200, json.dumps(counts).encode())
            return
        route = urlsplit(self.path).path
        if route not in READS:
            self.reply(404, b'{}')
            return
        new_mode = (ROOT / 'proxy-mode').read_text().strip()
        if new_mode != mode:
            mode = new_mode
            counts.clear()
        counts[route] = counts.get(route, 0) + 1
        if mode == 'cached':
            self.reply(200 if self.path in last else 503, last.get(self.path, b'{}'))
            return
        try:
            with opener.open(REAL + self.path, timeout=4) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            self.reply(error.code, error.read())
            return
        except OSError:
            self.reply(502, b'{}')
            return
        if route != '/server/files/metadata' and len(body) <= 262144:
            last[self.path] = body
        self.reply(200, body)

    def do_POST(self):
        counts['blocked mutations'] = counts.get('blocked mutations', 0) + 1
        self.reply(200, b'{"result":"ok"}')

    do_DELETE = do_POST


def server():
    return HTTPServer(('127.0.0.1', 7199), Handler)
