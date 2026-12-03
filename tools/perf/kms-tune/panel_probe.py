"""Read the scanned-out KMS pixels with rp.py, then sample ordered touches."""
import ctypes as ct
import fcntl
import json
import mmap
import os
from pathlib import Path
import signal
import struct
import sys
import time

import rp


SIZE = 800 * 480 * 4
Y = {'Home': 45, 'Files': 205}
HOLD = .24


class Probe(rp.Drm):
    def _map(self, fb):
        if fb in self.maps:
            return self.maps[fb]
        try:
            return super()._map(fb)
        except (OSError, ValueError, RuntimeError):
            # On this kernel a foreign GETFB handle often maps via PRIME only.
            command = rp.FbCmd(fb_id=fb)
            fcntl.ioctl(self.fd, 0xC01C64AD, command)
            fd = ct.c_int()
            function = self.lib.drmPrimeHandleToFD
            function.argtypes = (ct.c_int, ct.c_uint32, ct.c_uint32, ct.POINTER(ct.c_int))
            try:
                if not command.handle or function(self.fd, command.handle, os.O_CLOEXEC, ct.byref(fd)):
                    raise RuntimeError(f'Cannot map scanned-out KMS framebuffer {fb}')
                try:
                    self.maps[fb] = mmap.mmap(fd.value, SIZE, prot=mmap.PROT_READ)
                finally:
                    os.close(fd.value)
            finally:
                if command.handle:
                    fcntl.ioctl(self.fd, 0x40086409, struct.pack('=II', command.handle, 0))
            return self.maps[fb]

    def sample(self, points):
        page = self._map(self.current())
        return tuple(page[offset:offset + 3] for offset in points)


def pixel(x, y):
    return ((479 - y) * 800 + (799 - x)) * 4


def memory():
    stats = {}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name, _, rest = line.partition(':')
        if name in ('MemAvailable', 'CmaReleased'):
            stats[name] = int(rest.split()[0])
    if stats.get('MemAvailable', 0) <= 60 * 1024:
        raise RuntimeError(f'RAM floor crossed ({stats})')
    return stats


def main(arm, snapshots):
    probe = Probe()
    scanout, owner, active = rp.fbid()
    assert scanout and owner not in (None, 'fbcon') and active == 'active=1'
    assert probe.lib.drmIsMaster(probe.fd) == 0
    body = [pixel(x, y) for x in range(130, 780, 30) for y in range(30, 450, 33)]
    save = not (snapshots / 'Home.raw').exists()
    with open('/dev/input/event0', 'wb', buffering=0) as touch:
        for i in range(-2, 12):
            tab = 'Files' if i % 2 == 0 else 'Home'
            y = Y[tab]
            rail = [pixel(x, y + dy) for x in (14, 19, 38, 59, 83, 90) for dy in (-16, 0, 16)]
            before = probe.sample(rail)
            before_body = probe.sample(body)
            stats = memory()
            start = time.monotonic_ns()
            rp.touch(touch, 52, y, True, 1200 + i)
            first = None
            try:
                while time.monotonic_ns() - start < HOLD * 1e9:
                    if probe.sample(rail) != before:
                        first = (time.monotonic_ns() - start) / 1e6
                        break
                    time.sleep(.001)
                time.sleep(max(0., HOLD - (time.monotonic_ns() - start) / 1e9))
            finally:
                rp.touch(touch, 52, y, False, 0)
            time.sleep(.95 if i < 0 else .60)
            moved = probe.sample(body) != before_body
            if i < 0 and save:
                if not moved:
                    raise RuntimeError(f'Cannot capture {tab} after a failed warmup tap')
                (snapshots / f'{tab}.raw').write_bytes(probe._map(probe.current())[:SIZE])
            if i >= 0:
                print(json.dumps(dict(arm=arm, index=i, start_ns=start, end_ns=time.monotonic_ns(),
                                      touch_ms=first, tab=tab, moved=moved, **stats)), flush=True)
    os.close(probe.fd)


if __name__ == '__main__':
    def stop(signum, _frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    main(sys.argv[1], Path(sys.argv[2]))
