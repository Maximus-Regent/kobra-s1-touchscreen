"""Add per-mirror payload and UI CPU accounting to the existing host idle replay."""

from collections import Counter
from functools import wraps
import time


def instrument(kms):
    counters = Counter()
    original = kms.Scanout._mirror_front

    @wraps(original)
    def mirror(scanout):
        if not scanout._mirror_dirty:
            return original(scanout)
        damage = getattr(scanout, '_mirror_damage', (kms.FULL_FRAME,))
        if scanout._stale.get(scanout._front) or scanout._damage:
            damage = (kms.FULL_FRAME,)
        payload = sum(w * h * 4 for _, w, h in damage)
        started = time.thread_time_ns()
        result = original(scanout)
        counters.update(count=1, bytes=payload, cpu_ns=time.thread_time_ns() - started)
        return result

    kms.Scanout._mirror_front = mirror
    return counters
