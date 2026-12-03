"""Serve fixed Moonraker test data and execute rail taps in one process."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from time import sleep
import traceback
from urllib.parse import urlsplit

import exercise
from fakemoon import FakeMoonraker


STATUS = {
    'webhooks': {'state': 'ready'},
    'print_stats': {'state': 'standby', 'filename': ''},
    'extruder': {'temperature': 24, 'target': 0},
    'heater_bed': {'temperature': 23, 'target': 0},
    'mmu': {
        'num_gates': 4, 'gate': 0, 'gate_color': ['#ededee', '#394cb7', '#4f8064', '#000000'],
        'gate_material': ['PLA', 'PETG', 'PLA', ''], 'gate_status': [1, 1, 1, 0],
    },
}
RESPONSES = {
    '/printer/objects/query': {'status': STATUS},
    '/server/files/list': [],
    '/server/history/list': {'jobs': []},
    '/machine/device_power/devices': {'devices': []},
}


class FixtureMoonraker(FakeMoonraker):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/bench-ready':
            self.reply(200, {'fake': True})
        elif path in RESPONSES:
            self.reply(200, {'result': RESPONSES[path]})
        else:
            self.reply(404, {'error': {'message': 'No fixture for this route'}})


def main():
    server = ThreadingHTTPServer(('127.0.0.1', 7199), FixtureMoonraker)
    Thread(target=server.serve_forever, daemon=True).start()
    while True:
        request = Path('request.json')
        if not request.exists():
            sleep(.06)
            continue
        job = json.loads(request.read_text())
        request.unlink()
        arm = job['arm']
        assert arm in ('A1', 'B1', 'C1', 'C2', 'B2', 'A2')
        ok = False
        with open(arm + '.touch.jsonl', 'w') as output, open(arm + '.touch.err', 'w') as errors:
            try:
                exercise.main(job['stock'], job['app'], arm + '.jsonl', output)
                ok = True
            except Exception:
                traceback.print_exc(file=errors)
        Path('response.tmp').write_text('ok' if ok else 'failed')
        Path('response.tmp').replace('response')


if __name__ == '__main__':
    main()
