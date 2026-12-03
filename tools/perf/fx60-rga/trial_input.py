"""Exercise two rail tabs and send a second touch during a transition."""
from collections import deque
from pathlib import Path
import json
import os
import struct
import sys
import time

from panel_state import check_openers


class Trace:
    def __init__(self, stream):
        self.stream = stream
        self.events = deque(maxlen=64)

    def wait(self, pred, since=0, timeout=6):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            position = self.stream.tell()
            row = self.stream.readline()
            while row.endswith('\n'):
                if row.startswith('{'):
                    data = json.loads(row)
                    if data['event'] == 'error':
                        raise RuntimeError(data['traceback'])
                    self.events.append(data)
                position = self.stream.tell()
                row = self.stream.readline()
            self.stream.seek(position)
            for data in self.events:
                if data['ns'] > since and pred(data):
                    return data
            time.sleep(.01)
        raise RuntimeError(f'Timed out waiting for {self.stream.name}')


def tap(x, y, duration=.065):
    def event(kind, code, value):
        now = time.time_ns()
        return struct.pack('llHHi', now // 1_000_000_000, now // 1000 % 1_000_000, kind, code, value)

    with open('/dev/input/event0', 'wb', buffering=0) as dev:
        start = time.monotonic_ns()
        dev.write(event(3, 0x2f, 0) + event(3, 0x39, start % 60000) +
                  event(3, 0x35, 799 - x) + event(3, 0x36, 479 - y) +
                  event(1, 0x14a, 1) + event(0, 0, 0))
        time.sleep(duration)
        release = time.monotonic_ns()
        dev.write(event(3, 0x2f, 0) + event(1, 0x14a, 0) + event(3, 0x39, -1) + event(0, 0, 0))
    print(json.dumps(dict(event='inject', down_ns=start, ns=release, x=x, y=y)), flush=True)
    return start


def main(mode, log_path, stock, app):
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'fx60-rga':
        raise RuntimeError('Track must own the panel')
    if int(Path('/tmp/fx60-rga/app.pid').read_text()) != app:
        raise RuntimeError('App PID does not match')
    if os.readlink(f'/proc/{app}/cwd') != '/useremain/tmp/fx60-rga':
        raise RuntimeError('Unexpected test application directory')
    check_openers(stock, app)
    with Path(log_path).open() as stream:
        exercise(mode, Trace(stream))


def exercise(mode, trace):

    def paint(tab, since=0):
        return trace.wait(lambda row: row['event'] == 'paint' and row['view'] == ['browse', tab], since)

    def nav(tab, since):
        return trace.wait(lambda row: row['event'] == 'nav' and row['target'] == tab, since)

    if paint('home')['presented_ns'] is None:
        raise RuntimeError('Trial requires the pipeline KMS presenter')
    time.sleep(.7)  # Online steady state before the identical A/B inputs.
    for tab, y in [('filament', 124), ('home', 45)] * 2:
        start = tap(50, y)
        received = nav(tab, start)
        if mode != 'cut':
            trace.wait(lambda row: row['event'] == 'transition' and row['target'] == tab and
                       row['reason'] == 'completed', received['ns'])
        paint(tab, received['ns'])
        time.sleep(.12)

    if mode != 'cut':
        start = tap(50, 124)
        received = nav('filament', start)
        trace.wait(lambda row: row['event'] == 'prepare' and row['target'] == 'filament', received['ns'])
        time.sleep(.03)
        start = tap(50, 45)
        trace.wait(lambda row: row['event'] == 'transition' and row['target'] == 'filament' and
                   row['reason'] == 'input or state change', received['ns'])
        received = nav('home', start)
        paint('home', received['ns'])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
