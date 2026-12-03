"""Measure Light press feedback in the scanned-out page using rp.py."""
import json
import math
import mmap
import os
from pathlib import Path
import random
import signal
import statistics
import sys
import time

from rp import Drm, fbid, touch


X, Y = 686, 24
PX, PY = 671, 30  # Sample the pill background beside the glyph.
OFFSET = ((479 - PY) * 800 + (799 - PX)) * 4
HOLD_NS = 210_000_000
assert (Path('/tmp/panel.lock/owner').read_text().split()[0] == 'hotpath'
        and os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199')


def pixel(probe):
    fb, who, active = fbid()
    if not fb or active != 'active=1':
        raise RuntimeError('CRTC is not scanning a page')
    if fb not in probe.maps:
        if who == '[fbcon]':
            with open('/dev/fb0', 'rb', buffering=0) as console:
                probe.maps[fb] = mmap.mmap(console.fileno(), 1536000, prot=mmap.PROT_READ)
        else:
            probe._map(fb)
    return probe.maps[fb][OFFSET:OFFSET + 3], fb


def available_kib():
    with open('/proc/meminfo') as mem:
        return next(int(line.split()[1]) for line in mem if line.startswith('MemAvailable:'))


def scheduler(fd):
    if fd is None:
        return None
    return [int(field) for field in os.pread(fd, 128, 0).split()]


def run(label, count):
    rng = random.Random(904)
    probe = Drm()
    pid = Path('/tmp/hotpath/app.pid').read_text().strip()
    try:
        sched = os.open(f'/proc/{int(pid)}/schedstat', os.O_RDONLY | os.O_CLOEXEC)
    except FileNotFoundError:
        sched = None
    samples = []
    headroom = []
    try:
        with open('/dev/input/event0', 'wb', buffering=0) as device:
            for i in range(count):
                headroom.append(available_kib())
                assert headroom[-1] > 61440, headroom[-1]
                before, fb = pixel(probe)
                sched_before = scheduler(sched)
                sent = time.monotonic_ns()
                seen, released = None, False
                try:
                    touch(device, X, Y, True, 2000 + i)
                    written = time.monotonic_ns()
                    while time.monotonic_ns() - sent < 1_000_000_000:
                        if not released and time.monotonic_ns() - sent >= HOLD_NS:
                            touch(device, X, Y, False, 0)
                            released = True
                        value, fb = pixel(probe)
                        if value != before:
                            seen = time.monotonic_ns()
                            break
                        time.sleep(.0005)
                    sched_after = scheduler(sched)
                    time.sleep(max(0, (HOLD_NS - (time.monotonic_ns() - sent)) / 1e9))
                finally:
                    if not released:
                        touch(device, X, Y, False, 0)
                deltas = [a - b for a, b in zip(sched_after, sched_before)] if sched_after else [None] * 3
                samples.append(dict(t_ns=sent, write_ns=written, seen_ns=seen, fb=fb,
                                    ui_cpu_ns=deltas[0], ui_runqueue_ns=deltas[1], ui_slices=deltas[2],
                                    ms=None if seen is None else (seen - sent) / 1e6))
                time.sleep(rng.uniform(.50, .80))
    finally:
        if sched is not None:
            os.close(sched)
        for buffer in probe.maps.values():
            buffer.close()
        os.close(probe.fd)
    ok = sorted(tap['ms'] for tap in samples if tap['ms'] is not None)
    print(json.dumps(dict(arm=label, missed=count - len(ok), minimum_kib=min(headroom), samples=samples,
                          median=statistics.median(ok) if ok else None,
                          p95=ok[math.ceil(.95 * len(ok)) - 1] if ok else None,
                          spread=[ok[0], ok[-1]] if ok else None)))


def expired(_signal, _frame):
    raise TimeoutError('Scanned-pixel probe exceeded 45 seconds')


signal.signal(signal.SIGALRM, expired)
signal.alarm(45)
run(sys.argv[1], int(sys.argv[2]))
