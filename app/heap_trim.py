"""Return unused allocator pages once input is idle."""
import os
import time

from idle_work import IdleDeadline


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
        self.timer = IdleDeadline(lv, self._when_idle)
        self.request()

    def request(self, *, after_shed=False):
        if self.timer is None:
            return
        if not self.pending:
            self.pending = True
            self.request_at = time.monotonic() + 2
        elif not after_shed or self.shed_requested:
            return
        self.shed_requested |= after_shed
        self.schedule(self.app.touching() or self.app.modal_open())

    def warmup_done(self):
        """Return freed startup scratch without waiting for the regular cooldown."""
        if self.warming:
            self.warming = False
            self.request(after_shed=True)

    def _deadline(self):
        at = max(self.request_at, self.app.last_touch + 2)
        return at if self.shed_requested else max(at, self.last_trim + 30)

    def schedule(self, blocked):
        if self.pending:
            if blocked:
                self.timer.pause()
            else:
                self.timer.arm(self._deadline())

    def _when_idle(self, now):
        if self.app.touching() or self.app.modal_open():
            return
        at = self._deadline()
        if now < at:
            self.timer.arm(at)
            return
        if self.busy():
            self.request_at = now + 2
            self.timer.arm(self.request_at)
            return
        self.shed_requested = False
        self.last_trim = now
        self.pending = False
        self.trim(0)
