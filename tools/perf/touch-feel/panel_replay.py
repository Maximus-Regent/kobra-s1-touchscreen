"""Replay the seeded trace fixtures through event0 while the fixture owns the panel."""
import json
import os
from pathlib import Path
import struct
import time

from traces import traces


RUN = Path('/tmp/touch-feel')
EVENT = struct.Struct('@llHHi')


def frame(fd, x, y, track=None, down=None):
    events = [(3, 0x2f, 0)]
    if track is not None:
        events.append((3, 0x39, track))
    if x is not None:
        events += [(3, 0x35, 799 - x), (3, 0x36, 479 - y)]
    if down is not None:
        events.append((1, 0x14a, down))
    events.append((0, 0, 0))
    data = b''.join(EVENT.pack(0, 0, *event) for event in events)
    if os.write(fd, data) != len(data):
        raise RuntimeError('Incomplete input frame')


def request(command, value=0):
    path = RUN / 'reply'
    path.unlink(missing_ok=True)
    pending = RUN / 'request.tmp'
    pending.write_text(f'{command} {value}')
    pending.replace(RUN / 'request')
    deadline = time.monotonic() + 2
    while not path.is_file():
        if time.monotonic() >= deadline:
            raise TimeoutError(command)
        time.sleep(.02)
    return json.loads(path.read_text())


def wait_until(deadline):
    time.sleep(max(0, deadline - time.monotonic()))


def main():
    assert Path('/tmp/panel.lock/owner').read_text().split()[0] == 'touch-feel'
    fd = os.open('/dev/input/event0', os.O_WRONLY | os.O_CLOEXEC)
    try:
        track = 1
        print('trace,requested_page,actual_page,expected_click,actual_click', flush=True)
        for seed in range(3):
            for trace in traces(seed):
                initial_page, _, view = request('page', trace.page)
                assert initial_page == trace.page and view == ['browse', 'files']
                time.sleep(.12)
                _, x, y = trace.samples[0]
                start = time.monotonic()
                frame(fd, x, y, track, 1)
                try:
                    for ms, x, y in trace.samples[1:]:
                        wait_until(start + ms / 1000)
                        frame(fd, x, y)
                    wait_until(start + trace.release_ms / 1000)
                finally:
                    frame(fd, None, None, -1, 0)
                track += 1
                time.sleep(.38)
                page, clicks, _ = request('status')
                print(f'{trace.name},{trace.target},{page},{int(trace.kind == "tap")},{clicks}', flush=True)
    finally:
        os.close(fd)


if __name__ == '__main__':
    main()
