"""Run the isolated fixture, with one allowlisted Moonraker RTT probe."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fakemoon import H

QUERY = '/printer/objects/query?print_stats=state&extruder=temperature&heater_bed=temperature'
HEALTH_QUERY = '/printer/objects/query?mcu&system_stats&toolhead'


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


class Proxy(H):
    def send(self, code, reply):
        try:
            return super().send(code, reply)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_GET(self):
        if self.path not in (QUERY, HEALTH_QUERY) or self.headers.get('X-Print-Live-Probe') != '1':
            return super().do_GET()
        start = time.monotonic()
        try:
            if os.environ.get('PRINT_LIVE_HOST_CHECK') == '1':
                status = {'mcu': {'last_stats': {'bytes_retransmit': 0}}}
            else:
                with OPENER.open('http://127.0.0.1:7125' + self.path, timeout=2) as reply:
                    status = json.load(reply)['result']['status']
        except (ValueError, KeyError, OSError):
            return self.send(502, {'error': {'message': 'read-only RTT probe failed'}})
        self.send(200, {'result': {'status': status}, 'upstream_rtt_ms': (time.monotonic() - start) * 1000})


if __name__ == '__main__':
    if os.environ.get('PRINT_LIVE_HOST_CHECK') == '1':
        time.sleep(4)
    with ThreadingHTTPServer(('127.0.0.1', 7199), Proxy) as server:
        server.serve_forever()
