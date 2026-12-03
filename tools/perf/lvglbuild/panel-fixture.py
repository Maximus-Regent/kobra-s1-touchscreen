"""Serve the perf-lab catalog over loopback. There is no real upstream."""

import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import Replay


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, result, code=200):
        body = json.dumps(result).encode()
        self.send_response(code)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/bench-ready':
            self.reply({'lvglbuild': True})
            return
        try:
            phase = Path('phase').read_text().strip()
            replay = Replay()
            replay.printing = phase in ('printing', 'paused', 'complete', 'error')
            payload = replay.request(self.path)
            if self.path.startswith('/printer/objects/query'):
                status = payload['result']['status']
                status['print_stats'].update(state=phase, message='Test failure' if phase == 'error' else '')
            self.reply(payload)
        except (OSError, ValueError, RuntimeError, KeyError):
            self.reply({'error': 'No fixture for this request'}, 404)

    def do_POST(self):
        with open('fake-posts.log', 'a') as log:
            print(self.command, self.path, file=log)
        self.reply({'result': 'ok'})

    do_DELETE = do_POST


if __name__ == '__main__':
    HTTPServer(('127.0.0.1', int(os.environ.get('LVGLBUILD_FIXTURE_PORT', '7199'))), Handler).serve_forever()
