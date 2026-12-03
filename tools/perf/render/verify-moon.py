"""Extend the shared allowlisted proxy with deterministic render fixtures."""
import json
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from fakemoon import FakeMoonraker

DEMO_FILE = '0000-render-fixture.gcode'
FILES = [{'path': DEMO_FILE if i == 0 else '0000-render-fixture-%d.gcode' % i,
          'modified': 2_100_000_000 - i, 'size': 700} for i in range(8)]


def config():
    try:
        return json.loads(Path('fake.json').read_text())
    except FileNotFoundError:
        return {}


class RenderMoonraker(FakeMoonraker):
    def do_GET(self):
        path = urlsplit(self.path)
        cfg = config()
        if path.path != '/bench-ready' and cfg.get('down'):
            return self.reply(503, {'error': {'message': 'Synthetic disconnect'}})
        if path.path == '/server/files/list':
            return self.reply(200, {'result': FILES if cfg.get('fixture') else FILES[1:]})
        if path.path == '/server/history/list':
            return self.reply(200, {'result': {'jobs': []}})
        if path.path == '/server/files/metadata':
            name = parse_qs(path.query).get('filename', [''])[0]
            if name.startswith('0000-render-fixture'):
                # Hold the first thumbnail's metadata until the Start screen is visible.
                while config().get('hold_meta') and name == DEMO_FILE:
                    time.sleep(.1)
                return self.reply(200, {'result': {'estimated_time': 1800, 'filament_weight_total': 15,
                                                    'layer_count': 120, 'filament_type': 'PLA',
                                                    'filament_colors': ['#FF7700'], 'referenced_tools': [0]}})
        super().do_GET()

    def do_POST(self):
        with open('fake-posts.log', 'a') as log:
            log.write('%s %s\n' % (self.command, urlsplit(self.path).path))
        if config().get('post_delay'):
            time.sleep(2)
        message = config().get('post_error')
        if message:
            self.reply(400, {'error': {'message': message}})
        else:
            self.reply(200, {'result': 'ok'})

    do_DELETE = do_POST


if __name__ == '__main__':
    ThreadingHTTPServer(('127.0.0.1', 7199), RenderMoonraker).serve_forever()
