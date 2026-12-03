"""Admission and hysteresis for speculative UI allocations."""
import os
from threading import Event, Thread
import time

from kms_display import available_kib


MIB = 1024
GROW_KIB = 48 * MIB
GROW_MARGIN_KIB = 1 * MIB
TINT_START_KIB = 52 * MIB
TINT_RESERVE_KIB = TINT_START_KIB - GROW_KIB - GROW_MARGIN_KIB
TINT_CANCEL_KIB = 46 * MIB
TINT_ABORT_KIB = 44 * MIB
SHED_KIB = 44 * MIB
HARD_KIB = 40 * MIB
CEILING_KIB = 90 * MIB
REARM_KIB = 4 * MIB
SAMPLE_INTERVAL = .5
PAGE_KIB = os.sysconf('SC_PAGE_SIZE') // 1024
SOFT_SHED, HARD_SHED, LEAN_SHED = 1, 2, 3

# PSI is optional in the kernel. A missing file selects the MemAvailable
# trend fallback for this process without repeatedly probing procfs.
try:
    _PSI_FD = os.open('/proc/pressure/memory', os.O_RDONLY)
except OSError:
    _PSI_FD = None


def rss_kib():
    with open('/proc/self/statm') as statm:
        return int(statm.read().split()[1]) * PAGE_KIB


def psi_avg10():
    if _PSI_FD is None:
        return None
    try:
        for row in os.pread(_PSI_FD, 256, 0).splitlines():
            if row.startswith(b'some '):
                return float(next(value[6:] for value in row.split() if value.startswith(b'avg10=')))
    except (OSError, ValueError, StopIteration):
        pass
    return None


class MemoryBudget:
    def __init__(self, lean_requested):
        self.lean_requested = lean_requested
        self.level = 0
        self.previous = None
        self.sample_at = 0.0
        self.growth_blocked_at = None
        self.stopped = Event()
        self._caches = {}

    def register_cache(self, name, *, cost_kib, shed):
        """Register a UI-thread cache.

        cost_kib() reports the cache's current footprint, including pinned
        entries. shed(level) releases optional entries and returns False if a
        borrowed entry needs another attempt. Use can_grow(extra_kib) before
        allocating. Current cost is already reflected in the system readings.
        """
        if name in self._caches:
            raise ValueError(f'Cache already registered: {name}')
        self._caches[name] = cost_kib, shed

    def unregister_cache(self, name):
        """Remove a UI-thread registration when its owner is retired."""
        del self._caches[name]

    def cache_costs_kib(self):
        return {name: cost() for name, (cost, _) in self._caches.items()}

    def shed_caches(self, level):
        """Run on the UI thread once input and scanout are idle."""
        complete = True
        reclaimed = 0
        for cost, shed in tuple(self._caches.values()):
            before = cost()
            if shed(level) is False:
                complete = False
            reclaimed += max(0, before - cost())
        return complete, reclaimed

    def start(self, notify):
        def watch():
            try:
                os.setpriority(os.PRIO_PROCESS, 0, 19)
            except OSError:
                pass
            tint_low = False
            while not self.stopped.is_set():
                level = self.level
                now = time.monotonic()
                self.sample(now)
                blocked = self.growth_blocked_at
                available = self.previous[1] if self.previous is not None else 0
                recovered = not self.level and blocked is not None and available > blocked + REARM_KIB
                cancel_tint = available < TINT_CANCEL_KIB
                if self.level != level or recovered or (cancel_tint and not tint_low):
                    notify()
                tint_low = cancel_tint
                self.stopped.wait(max(.001, self.sample_at - time.monotonic()))

        Thread(target=watch, name='ui-memory', daemon=True).start()

    def sample(self, now):
        if now < self.sample_at:
            return
        self.sample_at = now + SAMPLE_INTERVAL
        available = available_kib()
        psi = psi_avg10()
        sinking = False
        if psi is None and self.previous is not None:
            then, last = self.previous
            elapsed = max(SAMPLE_INTERVAL, now - then)
            loss_rate = (last - available) / elapsed
            sinking = loss_rate >= 8 * MIB and available - loss_rate * 2 < SHED_KIB
        self.previous = now, available
        if available < HARD_KIB or rss_kib() >= CEILING_KIB:
            self.level = HARD_SHED
        elif available < SHED_KIB or sinking or (psi is not None and psi > 5):
            self.level = max(SOFT_SHED, self.level)
        elif available >= GROW_KIB:
            self.level = 0

    def can_grow(self, reserve_kib=0):
        if self.level or self.lean_requested():
            return False
        available = available_kib()
        if available < GROW_KIB + GROW_MARGIN_KIB + reserve_kib or rss_kib() + reserve_kib >= CEILING_KIB:
            self.growth_blocked_at = available
            return False
        return True
