# Reviewer-only fake Moonraker (port 7299). GETs: live through the existing read-only ssh tunnel
# (127.0.0.1:17125 -> printer :7125) with fallback to the shared recorded reads; never POSTs anything
# upstream. Overlay from $RR/fake.json: {"status": {...}, "down": bool, "hide_files": [substr...],
# "post_error": msg}. POST/DELETE are swallowed and logged to $RR/posts.log.
import hashlib, json, os, sys, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
RR = '/tmp/review-render'
REAL = 'http://127.0.0.1:17125'
REC = '/home/z/design-host/rec/'
MYREC = RR + '/rec/'


def cfg():
    try:
        return json.load(open(RR + '/fake.json'))
    except Exception:
        return {}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        c = cfg()
        if c.get('down'):
            time.sleep(5)
            return
        h = hashlib.sha1(self.path.encode()).hexdigest() + '.json'
        d = None
        if not os.environ.get('REPLAY'):
            try:
                with urllib.request.urlopen(REAL + self.path, timeout=8) as r:
                    d = json.loads(r.read())
                os.makedirs(MYREC, exist_ok=True)
                with open(MYREC + h, 'w') as f:
                    json.dump(d, f)
            except Exception:
                d = None
        for base in (MYREC, REC):
            if d is None:
                try:
                    d = json.load(open(base + h))
                except Exception:
                    pass
        if d is None:
            return self.send(503, {'error': {'code': 503, 'message': 'not recorded'}})
        if self.path.startswith('/printer/objects/query'):
            st = d['result']['status']
            for k, v in (c.get('status') or {}).items():
                st[k] = dict(st.get(k) or {}, **v) if isinstance(v, dict) else v
        if self.path.startswith('/server/files/list') and c.get('hide_files'):
            d['result'] = [f for f in d['result'] if not any(s in f['path'] for s in c['hide_files'])]
        self.send(200, d)

    def do_POST(self):
        c = cfg()
        with open(RR + '/posts.log', 'a') as f:
            f.write('%s %s %s\n' % (time.strftime('%H:%M:%S'), self.command, self.path))
        if c.get('post_error'):
            return self.send(400, {'error': {'code': 400, 'message': c['post_error']}})
        self.send(200, {'result': 'ok'})
    do_DELETE = do_POST


ThreadingHTTPServer(('127.0.0.1', 7299), H).serve_forever()
