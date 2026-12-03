"""review-pipeline printer-side probe (read-only on DRM; injects touches on event0).
rp.py fb                      -> scanned-out fb id + allocator (debugfs)
rp.py shot OUT.raw            -> dump the buffer the CRTC is scanning (GETFB+MAP_DUMB, root)
rp.py lat REPS X Y PX PY HOLD -> touch-down at logical X,Y; time until pixel at logical PX,PY changes
                                 in the scanned buffer (per-poll CRTC lookup). Prints ms per rep.
rp.py hold SECONDS            -> open card0 and hold it (master if first) for SECONDS
"""
import ctypes as ct, fcntl, mmap, os, struct, sys, time, random

D = '/sys/kernel/debug/dri/0/state'


def fbid():
    fb, who = None, None
    lines = open(D).read().splitlines()
    for i, l in enumerate(lines):
        if l.startswith('plane['):
            for m in lines[i + 1:i + 6]:
                m = m.strip()
                if m.startswith('fb='):
                    fb = int(m[3:])
                if m.startswith('allocated by'):
                    who = m.split('=', 1)[1].strip()
            break
    crtc_active = None
    for i, l in enumerate(lines):
        if l.startswith('crtc['):
            for m in lines[i + 1:i + 4]:
                if m.strip().startswith('active='):
                    crtc_active = m.strip()
    return fb, who, crtc_active


class Crtc(ct.Structure):
    _fields_ = [(f, ct.c_uint32) for f in ('crtc_id', 'buffer_id', 'x', 'y', 'width', 'height')] + [
        ('mode_valid', ct.c_int), ('mode', ct.c_uint8 * 68), ('gamma_size', ct.c_int)]


class FbCmd(ct.Structure):
    _fields_ = [(f, ct.c_uint32) for f in ('fb_id', 'width', 'height', 'pitch', 'bpp', 'depth', 'handle')]


class DumbMap(ct.Structure):
    _fields_ = [('handle', ct.c_uint32), ('pad', ct.c_uint32), ('offset', ct.c_uint64)]


class Drm:
    def __init__(self):
        self.fd = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC)
        self.lib = ct.CDLL('libdrm.so.2', use_errno=True)
        self.lib.drmModeGetCrtc.restype = ct.POINTER(Crtc)
        self.lib.drmModeGetCrtc.argtypes = (ct.c_int, ct.c_uint32)
        self.lib.drmModeFreeCrtc.argtypes = (ct.POINTER(Crtc),)
        self.lib.drmIsMaster.argtypes = (ct.c_int,)
        self.maps = {}
        self.crtc_id = 66

    def current(self):
        r = self.lib.drmModeGetCrtc(self.fd, self.crtc_id)
        v = r.contents.buffer_id
        self.lib.drmModeFreeCrtc(r)
        return v

    def map(self, fb):
        if fb not in self.maps:
            try:
                return self._map(fb)
            except (OSError, RuntimeError):
                fd = os.open('/dev/fb0', os.O_RDONLY)
                self.maps[fb] = mmap.mmap(fd, 1536000, prot=mmap.PROT_READ)
        return self.maps[fb]

    def _map(self, fb):
        if fb not in self.maps:
            c = FbCmd(fb_id=fb)
            fcntl.ioctl(self.fd, 0xC01C64AD, c)  # GETFB
            if not c.handle:
                raise RuntimeError('GETFB gave no handle')
            m = DumbMap(handle=c.handle)
            fcntl.ioctl(self.fd, 0xC01064B3, m)
            self.maps[fb] = mmap.mmap(self.fd, c.pitch * c.height, offset=m.offset, prot=mmap.PROT_READ)
        return self.maps[fb]


def ev(t, c, v):
    now = time.time()
    return struct.pack('llHHi', int(now), int((now % 1) * 1e6), t, c, v)


def touch(f, x, y, down, track):
    b = ev(3, 0x2f, 0)
    if down:
        b += ev(3, 0x39, track) + ev(3, 0x35, 799 - x) + ev(3, 0x36, 479 - y) + ev(1, 0x14a, 1)
    else:
        b += ev(3, 0x39, -1) + ev(1, 0x14a, 0)
    f.write(b + ev(0, 0, 0))


def main():
    cmd = sys.argv[1]
    if cmd == 'fb':
        print(*fbid())
    elif cmd == 'shot':
        d = Drm()
        fb = d.current()
        data = d.map(fb)[:]
        open(sys.argv[2], 'wb').write(data)
        nz = sum(1 for i in range(0, len(data), 4 * 997) if data[i:i + 3] != b'\0\0\0')
        print('fb', fb, 'bytes', len(data), 'nonblack_samples', nz, 'of', len(range(0, len(data), 4 * 997)))
    elif cmd == 'hold':
        d = Drm()
        print('holding card0 master=%d' % d.lib.drmIsMaster(d.fd), flush=True)
        time.sleep(float(sys.argv[2]))
    elif cmd == 'lat':
        reps, x, y, px, py, hold = map(float, sys.argv[2:8])
        reps, x, y, px, py = int(reps), int(x), int(y), int(px), int(py)
        off = ((479 - py) * 800 + (799 - px)) * 4
        d = Drm()
        f = open('/dev/input/event0', 'wb', buffering=0)
        out = []
        for r in range(reps):
            before = d.map(d.current())[off:off + 4]
            t0 = time.monotonic()
            touch(f, x, y, True, 1000 + r)
            seen, released = None, False
            while time.monotonic() - t0 < 1.5:
                if not released and time.monotonic() - t0 >= hold:
                    touch(f, x, y, False, 0)
                    released = True
                fb = d.current()
                if d.map(fb)[off:off + 4] != before:
                    seen = (time.monotonic() - t0) * 1000
                    break
                time.sleep(0.0005)
            while time.monotonic() - t0 < hold:
                time.sleep(0.005)
            if not released:
                touch(f, x, y, False, 0)
            out.append(seen)
            print('rep %d %s fb=%d' % (r, 'MISS' if seen is None else '%.2f' % seen, d.current()), flush=True)
            time.sleep(0.6 + random.random() * 0.3)
        ok = sorted(v for v in out if v is not None)
        if ok:
            p = lambda q: ok[min(len(ok) - 1, int(q * len(ok)))]
            print('SUMMARY n=%d miss=%d p50=%.2f p95=%.2f min=%.2f max=%.2f' % (
                len(ok), len(out) - len(ok), p(.5), p(.95), ok[0], ok[-1]))


if __name__ == '__main__':
    main()
