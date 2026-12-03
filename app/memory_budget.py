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


def rss_kib():
    with open('/proc/self/statm') as statm:
        return int(statm.read().split()[1]) * PAGE_KIB


def psi_avg10():
    try:
        with open('/proc/pressure/memory') as pressure:
            for row in pressure:
                if row.startswith('some '):
                    return float(next(value[6:] for value in row.split() if value.startswith('avg10=')))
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
            self.level = 2
        elif available < SHED_KIB or sinking or (psi is not None and psi > 5):
            self.level = max(1, self.level)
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
