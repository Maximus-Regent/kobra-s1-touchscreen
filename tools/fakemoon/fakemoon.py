# Test proxy for the screen app: GETs go to the real Moonraker with print state overlaid from
# /tmp/fake.json; POST/DELETE are swallowed (logged to /tmp/fake-posts.log) so nothing reaches the
# printer. See tools/README.md for the fault controls in fake.json.
import json, os, threading, time, urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

try:
    from fakemoon_ws import FakeSocket, synthetic_result
except ModuleNotFoundError as e:
    if e.name != 'fakemoon_ws':
        raise
    FakeSocket = None  # Keep legacy copies of this file usable over HTTP.

REAL = os.environ.get('KOBRA_FAKE_REAL', 'http://127.0.0.1:7125')
CONFIG = os.environ.get('KOBRA_FAKE_CONFIG', '/tmp/fake.json')
POST_LOG = os.environ.get('KOBRA_FAKE_POST_LOG', '/tmp/fake-posts.log')
COUNTS = Counter()
CACHE = {}


def cfg():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except Exception:
        return {}
class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass
    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        c = cfg()
        if FakeSocket is None and (os.environ.get('KOBRA_FAKE_LIVE_PRINT') == '1' or c.get('live_print')):
            return self.send(503, {'error': {'message': 'Isolated fixture helper is missing'}})
        url = urlsplit(self.path)
        path = url.path
        if path == '/websocket' and FakeSocket is not None:
            return FakeSocket(self, REAL, cfg).serve()
        if c.get('down'):
            self.close_connection = True
            time.sleep(5)
            return
        if path == '/moonclient-stats':
            return self.send(200, dict(COUNTS))
        if path == '/moonclient-ready':
            return self.send(200, {'pid': os.getpid()})
        if path == '/server/files/metadata' and c.get('metadata'):
            filename = parse_qs(url.query).get('filename', [None])[0]
            if filename in c['metadata']:
                COUNTS['local ' + path] += 1
                return self.send(200, {'result': c['metadata'][filename]})
        if FakeSocket is not None:
            result = synthetic_result(self.path, c)
            if result is not None:
                return self.send(*result)
        cache_mode = c.get('cached_reads')
        if self.path in CACHE and (cache_mode is True or cache_mode == path):
            COUNTS['cached ' + path] += 1
            d = json.loads(CACHE[self.path])
        else:
            with urllib.request.urlopen(REAL + self.path, timeout=8) as r:
                body = r.read()
            COUNTS['forward ' + path] += 1
            if os.environ.get('KOBRA_FAKE_CACHE_READS') == '1' and len(CACHE) < 64:
                CACHE[self.path] = body
            d = json.loads(body)
        if self.path.startswith('/printer/objects/query'):
            st = d['result']['status']
            for k, v in (c.get('status') or {}).items():
                st[k] = dict(st.get(k) or {}, **v) if isinstance(v, dict) else v
        self.send(200, d)
    def do_POST(self):
        c = cfg()
        with open(POST_LOG, 'a') as f:
            f.write('%s POST %s\n' % (time.strftime('%H:%M:%S'), self.path))
        delay = c.get('post_delay_ms', 0)
        if delay > 0:
            time.sleep(delay / 1000)
        if c.get('down') or c.get('post_disconnect'):
            self.close_connection = True
            return
        try:
            if c.get('post_error'):
                return self.send(400, {'error': {'code': 400, 'message': c['post_error']}})
            self.send(200, {'result': 'ok'})
        except (BrokenPipeError, ConnectionResetError):
            pass  # The test client may have timed out before the delayed reply.
    do_DELETE = do_POST
if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', int(os.environ.get('KOBRA_FAKE_PORT', 7199))), H).serve_forever()
