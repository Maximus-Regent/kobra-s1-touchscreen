"""Return unused allocator pages once input is idle."""
import os
import time


class HeapTrim:
    def __init__(self):
        self.timer = None
        self.trim = None
        self.shed_requested = False
        self.pending = False
        self.warming = True
        try:
            import ctypes
            libc = ctypes.CDLL(None)
            self.trim = libc.malloc_trim
        except (ImportError, OSError, AttributeError):
            return
        self.trim.argtypes = (ctypes.c_size_t,)
        self.trim.restype = ctypes.c_int
        try:
            glibc = (os.confstr('CS_GNU_LIBC_VERSION') or '').startswith('glibc ')
        except (OSError, ValueError):
            glibc = False
        if glibc and 'MALLOC_ARENA_MAX' not in os.environ:
            # Apply glibc's M_ARENA_MAX before Moonraker starts worker threads.
            libc.mallopt(-8, 1)

    def start(self, lv, app, *, busy=lambda: False):
        if self.trim is None:
            return
        self.app = app
        self.busy = busy
        self.last_trim = float('-inf')
        self.pending = True
        self.timer = lv.timer_create(self._when_idle, 2000, None)

    def request(self, *, after_shed=False):
        if self.timer is None:
            return
        self.shed_requested |= after_shed
        if not self.pending:
            self.pending = True
            self.timer.reset()
            self.timer.resume()

    def warmup_done(self):
        """Return freed startup scratch without waiting for the regular cooldown."""
        if self.warming:
            self.warming = False
            self.request(after_shed=True)

    def _when_idle(self, timer):
        now = time.monotonic()
        if self.app.touching() or self.app.modal_open() or now - self.app.last_touch < 2 or self.busy():
            return
        if not self.shed_requested and now - self.last_trim < 30:
            return
        self.shed_requested = False
        self.last_trim = now
        self.pending = False
        timer.pause()
        self.trim(0)
