# Test proxy for the screen app: GETs go to the real Moonraker with print state overlaid from
# /home/z/design-host/fake.json; POST/DELETE are swallowed (logged to /home/z/design-host/fake-posts.log) so nothing reaches the
# printer. fake.json: {"status": {...overlay...}, "down": bool, "post_error": "msg"|null}
import hashlib, json, os, sys, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

here = Path(__file__).resolve()
if len(here.parents) > 2:
    sys.path.insert(0, str(here.parents[2]))
try:
    from fakemoon_ws import FakeSocket, synthetic_result
except ModuleNotFoundError as e:
    if e.name != 'fakemoon_ws':
        raise
    FakeSocket = None

REAL = 'http://127.0.0.1:17125'   # ssh tunnel to the printer's Moonraker (reads only)
LEGACY_STATUS = ('/printer/objects/query?print_stats&virtual_sdcard=progress&display_status=progress'
                 '&extruder=temperature,target&heater_bed=temperature,target&gcode_move=speed_factor'
                 '&webhooks=state,state_message&toolhead=homed_axes'
                 '&mmu=gate_status,gate_color,gate_material,gate,num_gates,ttg_map,reason_for_pause'
                 '&mmu_machine=unit_0')
START_PHASE_STATUS = LEGACY_STATUS.replace('display_status=progress', 'display_status=progress,message').replace(
    'ttg_map,reason_for_pause', 'ttg_map,reason_for_pause,action,gate_temperature')


def record_path(path):
    return Path('/home/z/design-host/rec') / (hashlib.sha1(path.encode()).hexdigest() + '.json')


def replay_status():
    with record_path(LEGACY_STATUS).open() as f:
        return json.load(f)['result']['status']


def cfg():
    try:
        return json.load(open('/home/z/design-host/fake.json'))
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
        if FakeSocket is not None and urlsplit(self.path).path == '/websocket':
            return FakeSocket(self, None if os.environ.get('REPLAY') else REAL, cfg, replay_status).serve()
        if c.get('down'):
            self.close_connection = True
            time.sleep(5)
            return
        if FakeSocket is not None:
            result = synthetic_result(self.path, c)
            if result is not None:
                return self.send(*result)
        # record/replay: live reads are saved per path; with REPLAY set (or the printer away) the last copy is served
        rec = str(record_path(self.path))
        d = None
        if not os.environ.get('REPLAY'):
            try:
                with urllib.request.urlopen(REAL + self.path, timeout=8) as r:
                    d = json.loads(r.read())
                os.makedirs(os.path.dirname(rec), exist_ok=True)
                with open(rec + '.tmp', 'w') as f:
                    json.dump(d, f)
                os.replace(rec + '.tmp', rec)
            except Exception:
                d = None
        if d is None:
            try:
                path = Path(rec)
                if not path.exists() and self.path == START_PHASE_STATUS:
                    path = record_path(LEGACY_STATUS)
                d = json.loads(path.read_text())
            except Exception:
                return self.send(503, {'error': {'code': 503, 'message': 'not recorded'}})
        if self.path.startswith('/printer/objects/query'):
            st = d['result']['status']
            for k, v in (c.get('status') or {}).items():
                st[k] = dict(st.get(k) or {}, **v) if isinstance(v, dict) else v
        self.send(200, d)
    def do_POST(self):
        c = cfg()
        with open('/home/z/design-host/fake-posts.log', 'a') as f:
            f.write('%s POST %s\n' % (time.strftime('%H:%M:%S'), self.path))
        if c.get('post_error'):
            return self.send(400, {'error': {'code': 400, 'message': c['post_error']}})
        self.send(200, {'result': 'ok'})
    do_DELETE = do_POST
if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 7199), H).serve_forever()
