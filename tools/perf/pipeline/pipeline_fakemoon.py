# Test proxy for the screen app: GETs go to the real Moonraker with print state overlaid from
# /tmp/pipeline/fake.json; POST/DELETE are swallowed (logged to /tmp/pipeline/fake-posts.log) so nothing reaches the
# printer. fake.json: {"status": {...overlay...}, "down": bool, "post_error": "msg"|null}
import json, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
REAL = 'http://127.0.0.1:7125'
def cfg():
    try:
        return json.load(open('/tmp/pipeline/fake.json'))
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
        c = cfg()
        if c.get('down'):
            time.sleep(5); return
        with urllib.request.urlopen(REAL + self.path, timeout=8) as r:
            d = json.loads(r.read())
        if self.path.startswith('/printer/objects/query'):
            st = d['result']['status']
            for k, v in (c.get('status') or {}).items():
                st[k] = dict(st.get(k) or {}, **v) if isinstance(v, dict) else v
        self.send(200, d)
    def do_POST(self):
        c = cfg()
        with open('/tmp/pipeline/fake-posts.log', 'a') as f:
            f.write('%s POST %s\n' % (time.strftime('%H:%M:%S'), self.path))
        if c.get('post_error'):
            return self.send(400, {'error': {'code': 400, 'message': c['post_error']}})
        self.send(200, {'result': 'ok'})
    do_DELETE = do_POST
ThreadingHTTPServer(('127.0.0.1', 7199), H).serve_forever()
