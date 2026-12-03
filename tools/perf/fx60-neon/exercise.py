"""Inject rail-only test taps into a verified isolated app."""
import json
from pathlib import Path
import struct
import sys
import time

from panel_state import check_openers

runtime = Path('/tmp/fx60-neon')


def tap(fd, x, y, output):
    def event(kind, code, value):
        return struct.pack('llHHi', 0, 0, kind, code, value)

    def position(code, value):
        return event(3, code, value)

    down = position(0x2f, 0) + position(0x39, 100) + position(0x35, 799 - x) + position(0x36, 479 - y)
    when = time.monotonic_ns()
    fd.write(down + event(1, 0x14a, 1) + event(0, 0, 0))
    time.sleep(.07)
    fd.write(position(0x2f, 0) + position(0x39, -1) + event(1, 0x14a, 0) + event(0, 0, 0))
    print(json.dumps({'kind': 'inject', 'down': when, 'up': time.monotonic_ns(), 'y': y}), file=output, flush=True)


def wait_for(log, kind, **expected):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        for line in log:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get('kind') == kind and all(row.get(k) == v for k, v in expected.items()):
                return row
        time.sleep(.01)
    raise RuntimeError(f'missing {kind} {expected}')


def main(stock, expected_pid, log_path, output=sys.stdout):
    owner = Path('/tmp/panel.lock/owner').read_text().split()
    if owner[0] != 'fx60-neon' or int((runtime / 'app.pid').read_text()) != expected_pid:
        raise RuntimeError('FX60 app or lock mismatch')
    check_openers(stock, expected_pid)
    with open(log_path) as log, open('/dev/input/event0', 'wb', buffering=0) as fd:
        app = wait_for(log, 'app')
        if bool(app['effect']) != app['loaded']:
            raise RuntimeError('candidate did not load its compositor')
        started = 'transition_started' if app['loaded'] else 'nav_return'
        for _ in range(3):
            tap(fd, 52, 118, output)
            wait_for(log, started, tab='filament')
            time.sleep(.55)
            tap(fd, 52, 38, output)
            wait_for(log, started, tab='home')
            time.sleep(.55)
        tap(fd, 52, 118, output)
        wait_for(log, started, tab='filament')
        time.sleep(.035)
        tap(fd, 52, 38, output)
        wait_for(log, started, tab='home')
        time.sleep(.6)


if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3])
