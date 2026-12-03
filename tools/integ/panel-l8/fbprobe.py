"""Read-only framebuffer sampling and timestamped evdev gestures on the Kobra."""
import argparse
import csv
import mmap
import os
import struct
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic_ns, sleep
from zlib import crc32

EVENT = struct.Struct("@llHHi")
WIDTH = 800
HEIGHT = 480
SECOND = 1_000_000_000


class Framebuffer:
    def __init__(self):
        sysfs = Path("/sys/class/graphics/fb0")
        size = (sysfs / "virtual_size").read_text().strip()
        pan = (sysfs / "pan").read_text().strip()
        stride = int((sysfs / "stride").read_text())
        bits = int((sysfs / "bits_per_pixel").read_text())
        if (size, pan, stride, bits) != ("800,480", "0,0", 3200, 32):
            raise ValueError(f"unsupported fb0 geometry: {size=}, {pan=}, {stride=}, {bits=}")
        with open("/dev/fb0", "rb") as device:
            self.memory = mmap.mmap(device.fileno(), stride * HEIGHT, access=mmap.ACCESS_READ)
        self.stride = stride

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.memory.close()

    def region(self, roi, rows, rotation=180, *, full_rows=False):
        x, y, w, h = roi
        if not (0 <= x < x + w <= WIDTH and 0 <= y < y + h <= HEIGHT):
            raise ValueError(f"invalid logical ROI {roi}")
        if rotation == 180:
            x, y = WIDTH - x - w, HEIGHT - y - h
        count = min(h, rows)
        spans = []
        for i in range(count):
            row = (y + (2 * i + 1) * h // (2 * count)) * self.stride + 4 * x
            if full_rows or w <= 160:
                spans.append(slice(row, row + 4 * w))
                continue
            # Stagger short strips across wide regions to limit uncached fbdev reads.
            for column in range(8):
                left, right = column * w // 8, (column + 1) * w // 8
                offset = left + ((i * 11 + column * 7) % (right - left - 15))
                spans.append(slice(row + 4 * offset, row + 4 * (offset + 16)))
        return Region(self.memory, spans)


class Region:
    def __init__(self, buffer, spans):
        self.buffer = buffer
        self.spans = spans
        self.previous = None

    def sample(self):
        signature = 0
        for span in self.spans:
            signature = crc32(self.buffer[span], signature)
        stamp = monotonic_ns()
        changed = self.previous is not None and self.previous != signature
        self.previous = signature
        return stamp, changed, signature


class Touch:
    """Write one complete MT protocol B frame per event update."""
    def __init__(self):
        self.device = open("/dev/input/event0", "wb", buffering=0)
        self.tracking_id = monotonic_ns() % 60000
        self.down = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        try:
            if self.down:
                self.frame(None, down=False)
        finally:
            self.device.close()

    def frame(self, point, down=None):
        events = [(3, 0x2f, 0)]
        if down is not None:
            self.tracking_id = (self.tracking_id + 1) % 60000
            events.append((3, 0x39, self.tracking_id if down else -1))
        if point is not None:
            x, y = point
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                raise ValueError(f"invalid logical touch {point}")
            events.extend(((3, 0x35, WIDTH - 1 - x), (3, 0x36, HEIGHT - 1 - y)))
        if down is not None:
            events.append((1, 0x14a, int(down)))
        events.append((0, 0, 0))
        data = b"".join(EVENT.pack(0, 0, *e) for e in events)
        if down:
            self.down = True
        stamp = monotonic_ns()
        if self.device.write(data) != len(data):
            raise OSError("partial evdev frame write")
        if down is False:
            self.down = False
        return stamp


def gesture(start, hold_ms, end=None, move_ms=250, points=20):
    """List (offset_ns, event, point, down) for a tap, hold, or eased swipe."""
    end_ns = int(hold_ms * 1_000_000)
    frames = [(0, "down", start, True)]
    if end is not None:
        move_ns = int(move_ms * 1_000_000)
        if move_ns >= end_ns or points < 2:
            raise ValueError("swipe needs at least two points and must end before release")
        for i in range(1, points + 1):
            t = i / points
            fraction = t * t * (3 - 2 * t)
            point = tuple(round(a + (b - a) * fraction) for a, b in zip(start, end))
            frames.append((end_ns - move_ns + move_ns * i // points, "move", point, None))
    frames.append((end_ns, "up", None, False))
    return frames


def capture(region, seconds, hz, touch=None, frames=(), delay=.15):
    """Capture timestamped signature changes and input writes in one loop."""
    now = monotonic_ns()
    stop = now + int(seconds * SECOND)
    first_input = now + int(delay * SECOND)
    period = round(SECOND / hz)
    next_sample = now
    frame = iter(frames)
    event = next(frame, None)
    changes, inputs, gaps = [], [], []
    last = None
    while now < stop:
        if event is not None and now >= first_input + event[0]:
            offset, name, point, down = event
            stamp = touch.frame(point, down)
            inputs.append((stamp, name, point))
            event = next(frame, None)
        if now >= next_sample:
            stamp, changed, signature = region.sample()
            if last is not None:
                gaps.append(stamp - last)
            last = stamp
            if changed:
                changes.append((stamp, signature))
            next_sample += (max(0, stamp - next_sample) // period + 1) * period
        due = next_sample if event is None else min(next_sample, first_input + event[0])
        now = monotonic_ns()
        wait = min(due, stop) - now
        if wait > 0:
            sleep(wait / SECOND)
        now = monotonic_ns()
    if event is not None:
        raise RuntimeError("capture ended before all input events were written")
    return changes, inputs, gaps


def values(text):
    return tuple(map(int, text.split(",")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roi", type=values, default=(0, 0, WIDTH, HEIGHT), metavar="X,Y,W,H")
    parser.add_argument("--hz", type=int, default=120)
    parser.add_argument("--rows", type=int, default=12)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    parser.add_argument("--full-rows", action="store_true", help="read the entire width of each sampled row")
    parser.add_argument("--touch", type=values, metavar="X,Y")
    parser.add_argument("--end", type=values, metavar="X,Y", help="swipe endpoint")
    parser.add_argument("--hold-ms", type=int, default=110)
    args = parser.parse_args()
    if not (1 <= args.hz <= 500 and 1 <= args.rows <= HEIGHT and 0 < args.seconds <= 120):
        parser.error("sample limits are 1–500 Hz, 1–480 rows, and up to 120 seconds")
    if args.touch is None and args.end is not None:
        parser.error("--end requires --touch")
    with ExitStack() as context:
        fb = context.enter_context(Framebuffer())
        region = fb.region(args.roi, args.rows, args.rotation, full_rows=args.full_rows)
        touch, frames = None, ()
        if args.touch is not None:
            require_bench_app()
            touch = context.enter_context(Touch())
            frames = gesture(args.touch, args.hold_ms, args.end)
        changes, inputs, gaps = capture(region, args.seconds, args.hz, touch, frames)
    writer = csv.writer(sys.stdout)
    writer.writerow(("ts_ns", "kind", "data"))
    writer.writerows(sorted(
        [(stamp, "change", f"{signature:08x}") for stamp, signature in changes]
        + [(stamp, name, point) for stamp, name, point in inputs]
    ))
    if gaps:
        print(f"{len(gaps) + 1} samples, max gap {max(gaps) / 1e6:.1f} ms", file=sys.stderr)


def require_bench_app():
    """Allow input only to the track's running app under its lock."""
    cwd = Path.cwd()
    if cwd.parent.name != "bench-results" or len(cwd.parents) < 3 or cwd.parents[2] != Path("/useremain/tmp"):
        raise RuntimeError("touch injection requires the track's bench-results session directory")
    track = cwd.parents[1].name
    lock = Path("/tmp/panel.lock/owner").read_text().split()
    if not lock or track != lock[0]:
        raise RuntimeError("touch injection requires the session directory under the track's panel lock")
    if not Path("app.ready").is_file():
        raise RuntimeError("bench app did not signal Home readiness")
    pid = int(Path("/tmp/integ/app.pid").read_text())
    proc = Path("/proc") / str(pid)
    if (proc / "cwd").resolve() != cwd.parents[1] / Path("source").read_text().strip():
        raise RuntimeError("app PID is not running in the locked track")
    env = (proc / "environ").read_bytes().split(b"\0")
    pid_path = os.fsencode("/tmp/integ/app.pid")
    if (b"KOBRA_MOONRAKER=http://127.0.0.1:7199" not in env or
            b"KOBRA_APP_PID_PATH=" + pid_path not in env):
        raise RuntimeError("app PID is not the session's fake-Moonraker app")
    return pid


if __name__ == "__main__":
    main()
