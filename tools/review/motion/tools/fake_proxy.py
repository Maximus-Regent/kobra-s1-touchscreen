# Test proxy for the screen app: GETs go to the real Moonraker with print state overlaid from
# fake.json in this app copy. POST/DELETE are swallowed and logged to fake-posts.log so nothing reaches the
# printer. fake.json: {"status": {...overlay...}, "down": bool, "post_error": "msg"|null}
import json, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
REAL = 'http://127.0.0.1:7125'
ROOT = Path(__file__).resolve().parent
READS = {'/printer/objects/query', '/machine/device_power/devices', '/server/files/list',
         '/server/files/metadata', '/server/history/list'}
def cfg():
    try:
        return json.loads((ROOT / 'fake.json').read_text())
    except Exception:
        return {}
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == '/motion-ready':
            self.send(200, {'fake': True})
            return
        if urlsplit(self.path).path not in READS:
            self.send(403, {'error': {'message': 'Read endpoint unavailable in panel tests'}})
            return
        c = cfg()
        if c.get('down'):
            time.sleep(5); return
        try:
            with urllib.request.urlopen(REAL + self.path, timeout=8) as r:
                d = json.loads(r.read())
        except HTTPError as error:
            self.send(error.code, {'error': {'message': error.reason}})
            return
        except (OSError, ValueError):
            self.send(502, {'error': {'message': 'Moonraker read unavailable'}})
            return
        if self.path.startswith('/printer/objects/query'):
            st = d['result']['status']
            for k, v in (c.get('status') or {}).items():
                st[k] = dict(st.get(k) or {}, **v) if isinstance(v, dict) else v
        self.send(200, d)
    def do_POST(self):
        c = cfg()
        with (ROOT / 'fake-posts.log').open('a') as f:
            f.write('%s %.3f %s %s\n' % (time.strftime('%H:%M:%S'), time.monotonic(), self.command, self.path))
        if c.get('post_error'):
            return self.send(400, {'error': {'code': 400, 'message': c['post_error']}})
        self.send(200, {'result': 'ok'})
    do_DELETE = do_POST
ThreadingHTTPServer(('127.0.0.1', 7199), H).serve_forever()
