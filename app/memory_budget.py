"""Admission and hysteresis for speculative UI allocations."""
import os

from kms_display import available_kib


MIB = 1024
GROW_KIB = 48 * MIB
TINT_START_KIB = 50 * MIB
TINT_CANCEL_KIB = 46 * MIB
TINT_ABORT_KIB = 44 * MIB
SHED_KIB = 44 * MIB
HARD_KIB = 40 * MIB
CEILING_KIB = 90 * MIB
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
        return (not self.level and not self.lean_requested() and
                available_kib() >= GROW_KIB + reserve_kib and rss_kib() + reserve_kib < CEILING_KIB)
