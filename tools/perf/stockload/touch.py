"""The four non-settings rail tabs only. Synthetic input targets a guarded fake-API copy."""
import os
import struct
import sys
import time
from pathlib import Path


def event(kind, code, value):
    now = time.time_ns()
    return struct.pack('@llHHi', now // 10**9, now // 1000 % 10**6, kind, code, value)


pid = int(sys.argv[1])
duration = float(sys.argv[2])
stop = time.monotonic() + duration
tracking = 50000
actions = (126, 206, 286, 46)
with open('/dev/input/event0', 'wb', buffering=0) as device:
    while time.monotonic() < stop:
        for y in actions:
            if (Path('/tmp/panel.lock/owner').read_text().split()[0] != 'stockload'
                    or int(Path('/tmp/stockload/app.pid').read_text()) != pid
                    or not os.readlink('/proc/%d/cwd' % pid).startswith('/tmp/stockload/')
                    or time.monotonic() >= stop):
                raise SystemExit
            tracking += 1
            device.write(event(3, 0x2f, 0) + event(3, 0x39, tracking) + event(3, 0x35, 751)
                         + event(3, 0x36, 479 - y) + event(1, 0x14a, 1) + event(0, 0, 0))
            time.sleep(.14)
            device.write(event(3, 0x2f, 0) + event(3, 0x39, -1) + event(1, 0x14a, 0) + event(0, 0, 0))
            print(y, flush=True)
            time.sleep(.96)
