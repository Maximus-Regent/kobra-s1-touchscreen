"""Inject a timestamped, multi-point contact in logical panel coordinates."""
import argparse
from pathlib import Path
import struct
import time


def frame(device, x=None, y=None, down=None, tracking_id=None):
    wall = time.time()
    sec = int(wall)
    usec = int((wall - sec) * 1_000_000)

    def event(kind, code, value):
        return struct.pack('llHHi', sec, usec, kind, code, value)

    data = event(3, 0x2f, 0)  # ABS_MT_SLOT
    if tracking_id is not None:
        data += event(3, 0x39, tracking_id)
    if x is not None:
        data += event(3, 0x35, 799 - x) + event(3, 0x36, 479 - y)
    if down is not None:
        data += event(1, 0x14a, int(down))
    device.write(data + event(0, 0, 0))


def contact(x, y, x2, y2, duration, dwell=.035, hz=120):
    """Yield (relative seconds, x, y, down, tracking ID); paths ease in and out."""
    yield 0, x, y, True, time.monotonic_ns() % 60_000
    if (x, y) != (x2, y2):
        steps = max(2, round((duration - dwell) * hz))
        for i in range(1, steps + 1):
            t = i / steps
            pos = t * t * (3 - 2 * t)
            yield dwell + t * (duration - dwell), round(x + pos * (x2 - x)), round(y + pos * (y2 - y)), None, None
    yield duration + (1 / hz if (x, y) != (x2, y2) else 0), None, None, False, -1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('x', type=int)
    parser.add_argument('y', type=int)
    parser.add_argument('x2', type=int)
    parser.add_argument('y2', type=int)
    parser.add_argument('--duration', type=float, default=.25)
    args = parser.parse_args()
    if not (.035 < args.duration <= 8 and 0 <= args.x < 800 and 0 <= args.x2 < 800
            and 0 <= args.y < 480 and 0 <= args.y2 < 480):
        parser.error('coordinates must be on the panel and duration between 35 ms and 8 s')
    try:
        owner = Path('/tmp/panel.lock/owner').read_text().split()[0]
        pid = int((Path(__file__).resolve().parent / 'probe.pid').read_text())
        probe = Path('/proc/%d/cmdline' % pid).read_bytes()
    except (OSError, ValueError, IndexError):
        parser.error('requires an active motion panel probe and lock')
    if owner != 'review-motion' or b'panel_probe.py' not in probe:
        parser.error('requires an active motion panel probe and lock')
    with open('/dev/input/event0', 'wb', buffering=0) as device:
        start = time.monotonic()
        for when, *params in contact(args.x, args.y, args.x2, args.y2, args.duration):
            time.sleep(max(0, start + when - time.monotonic()))
            frame(device, *params)


if __name__ == '__main__':
    main()
