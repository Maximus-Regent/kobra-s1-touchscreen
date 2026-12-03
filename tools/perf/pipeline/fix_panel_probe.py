"""Timing and ordered-input probes for the locked panel, using the review's rp.py."""
import json
import math
import mmap
import os
from pathlib import Path
import random
import socket
import statistics
import sys
import time

from bench_memory import require_headroom
from rp import Drm, fbid, touch


R = Path('/tmp/pipeline')
X, Y = 496, 245
OFFSET = ((479 - Y) * 800 + (799 - X)) * 4
QUERY = (b'GET /printer/objects/query?toolhead=homed_axes&print_stats=state HTTP/1.0\r\n'
         b'Host: 127.0.0.1:7199\r\nConnection: close\r\n\r\n')


def stat(pid):
    fields = (Path('/proc') / str(pid) / 'stat').read_text().rsplit(') ', 1)[-1].split()
    return int(fields[16]), int(fields[11]) + int(fields[12])


def summary(values):
    values = sorted(values)
    return dict(n=len(values), median=round(statistics.median(values), 2),
                p95=round(values[math.ceil(.95 * len(values)) - 1], 2),
                min=round(values[0], 2), max=round(values[-1], 2)) if values else None


def query_print_state():
    with socket.socket() as connection:
        connection.settimeout(2)
        connection.connect(('127.0.0.1', 7199))
        connection.sendall(QUERY)
        with connection.makefile('rb') as response:
            status = response.readline(4096).split()
            if len(status) < 2 or status[1] != b'200':
                raise RuntimeError(f'Fake Moonraker returned {status}')
            while response.readline(4096) not in (b'', b'\r\n'):
                pass
            return json.loads(response.read(16384))['result']['status']['print_stats']['state']


def latency(label, nr, gklib):
    rng = random.Random(904)
    drm = Drm()
    pid = int((R / 'app.pid').read_text())
    ui_nice, ui_cpu = stat(pid)
    gk_nice, gk_cpu = stat(gklib)
    assert gk_nice == -5
    assert Path(f'/proc/{pid}/oom_score_adj').read_text().strip() == '250'
    records = []
    headroom = []

    def pixel(fb):
        if fb not in drm.maps:
            # Fall back to /dev/fb0 only when the CRTC really scans fbcon.
            console = fbid()
            if console[:2] == (fb, '[fbcon]'):
                with open('/dev/fb0', 'rb', buffering=0) as file:
                    drm.maps[fb] = mmap.mmap(file.fileno(), 1536000, prot=mmap.PROT_READ)
            else:
                drm._map(fb)
        return drm.maps[fb][OFFSET:OFFSET + 3]

    window = time.monotonic()
    with open('/dev/input/event0', 'wb', buffering=0) as device:
        for index in range(nr):
            headroom.append(require_headroom(extra_kib=1024))
            before_fb = drm.current()
            before = pixel(before_fb)
            injected = time.monotonic_ns()
            touch(device, X, Y, True, index + 2000)
            measured, released = None, False
            try:
                while time.monotonic_ns() - injected < 1_000_000_000:
                    now = time.monotonic_ns()
                    if not released and now - injected >= 110_000_000:
                        touch(device, X, Y, False, 0)
                        released = True
                    fb = drm.current()
                    if pixel(fb) != before:
                        measured = (time.monotonic_ns() - injected) / 1e6
                        break
                    time.sleep(.0005)
                time.sleep(max(0, .110 - (time.monotonic_ns() - injected) / 1e9))
            finally:
                if not released:
                    touch(device, X, Y, False, 0)
            sent = time.monotonic_ns()
            state = query_print_state()
            assert state not in ('printing', 'paused'), state
            rtt = (time.monotonic_ns() - sent) / 1e6
            records.append(dict(t_ns=injected, ms=measured, fb=fb, query_ms=rtt))
            time.sleep(rng.uniform(.35, .51))
    seconds = time.monotonic() - window
    ticks = os.sysconf('SC_CLK_TCK')
    gk_percent = (stat(gklib)[1] - gk_cpu) * 100 / (seconds * ticks)
    ui_percent = (stat(pid)[1] - ui_cpu) * 100 / (seconds * ticks)
    print(json.dumps(dict(arm=label, nice=ui_nice, gklib_nice=gk_nice, gklib_pct=round(gk_percent, 2),
                          ui_pct=round(ui_percent, 2), minimum_kib=min(headroom), samples=records,
                          touch_to_scanout_ms=summary([tap['ms'] for tap in records if tap['ms'] is not None]),
                          missed=sum(tap['ms'] is None for tap in records),
                          moonraker_ms=summary([tap['query_ms'] for tap in records]))), flush=True)
    for buffer in drm.maps.values():
        buffer.close()
    os.close(drm.fd)


def request(command, response):
    target = R / response
    target.unlink(missing_ok=True)
    temporary = R / 'request.tmp'
    temporary.write_text(command)
    temporary.replace(R / 'request')
    deadline = time.monotonic() + (5 if command == 'pace' else 2)
    while time.monotonic() < deadline:
        if target.is_file():
            value = target.read_text()
            if value or response == 'dimmed':
                return value
        time.sleep(.001)
    raise RuntimeError(f'App did not answer {command}')


def edges(label, test_wake):
    def clicks():
        return int(request('count', 'count'))

    with open('/dev/input/event0', 'wb', buffering=0) as device:
        for stall_ms, count in ((50, 2), (150, 4), (300, 6)):
            require_headroom(extra_kib=1024)
            for attempt in range(3):
                before = clicks()
                start = int(request(f'stall {stall_ms}', 'stall-start'))
                for i in range(count):
                    touch(device, X, Y, True, i + 3000)
                    time.sleep(.003)
                    touch(device, X, Y, False, 0)
                    if i + 1 < count:
                        time.sleep(.003)
                occupied = (time.monotonic_ns() - start) / 1e6
                delivered = clicks() - before
                if occupied < stall_ms:
                    break
                print(f'{label} stall {stall_ms} ms: trial {attempt + 1} ended outside the window '
                      f'at {occupied:.1f} ms', flush=True)
            else:
                raise RuntimeError(f'No valid injection window for the {stall_ms} ms stall')
            print(f'{label} stall {stall_ms} ms: {delivered}/{count} clicks, burst finished at {occupied:.1f} ms',
                  flush=True)
            assert delivered == (count if test_wake else 0)
        if test_wake:
            before = clicks()
            request('dim', 'dimmed')
            touch(device, X, Y, True, 4000)
            time.sleep(.1)
            brightness = Path('/sys/class/backlight/backlight/brightness')
            assert brightness.read_text().strip() == '255', 'Wake did not brighten before release'
            touch(device, X, Y, False, 0)
            time.sleep(.15)
            touch(device, X, Y, True, 4001)
            time.sleep(.07)
            touch(device, X, Y, False, 0)
            assert clicks() == before + 1
            print('Wake brightened before lift and the +150 ms tap delivered exactly one click', flush=True)


if __name__ == '__main__':
    assert (Path('/tmp/panel.lock/owner').read_text().split()[0] == 'pipeline'
            and os.environ.get('KOBRA_MOONRAKER') == 'http://127.0.0.1:7199'), 'Use the pipeline panel slot'
    command, label, *args = sys.argv[1:]
    if command == 'lat':
        latency(label, *map(int, args))
    elif command == 'dim':
        request('dim', 'dimmed')
    elif command == 'pace':
        stamps = json.loads(request('pace', 'pace'))
        interval = [(b - a) / 1e6 for a, b in zip(stamps, stamps[1:])]
        print(f'{label} pacing: {len(stamps)} KMS presentations, '
              f'vblank delta ms {summary(interval)}', flush=True)
    else:
        edges(label, label.startswith('candidate'))
