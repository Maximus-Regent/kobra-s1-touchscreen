"""Drive the adaptive admission and watchdog at exact thresholds."""
import sys
import threading
import time


sys.path.insert(0, sys.argv[1])
import memory_budget as m


margin = getattr(m, 'GROW_MARGIN_KIB', 0)
available = [49 * 1024 + margin]
rss = [65 * 1024]
psi = [None]
lean = [False]
m.available_kib = lambda: available[0]
m.rss_kib = lambda: rss[0]
m.psi_avg10 = lambda: psi[0]
budget = m.MemoryBudget(lambda: lean[0])
assert budget.can_grow(1024) and not budget.can_grow(1025)
available[0] = 49 * 1024
budget.sample(0)
available[0] = 45 * 1024
budget.sample(.25)
assert not budget.level
budget.sample(.5)
assert budget.level == 1  # 8 MiB/s projects below 44 MiB.
available[0] = 47 * 1024
budget.sample(1)
assert budget.level == 1 and not budget.can_grow()
available[0] = 48 * 1024
budget.sample(1.5)
assert budget.level == 0
psi[0] = 5.0
budget.sample(2)
assert budget.level == 0
psi[0] = 5.01
budget.sample(2.5)
assert budget.level == 1
available[0] = 40 * 1024 - 1
budget.sample(3)
assert budget.level == 2
available[0] = 70 * 1024
psi[0] = None
budget.sample(3.5)
assert budget.level == 0 and budget.can_grow(4096)
lean[0] = True
assert not budget.can_grow()
lean[0] = False
rss[0] = m.CEILING_KIB
budget.sample(4)
assert budget.level == 2 and not budget.can_grow()
print('48/44/40 admission, hysteresis, 500 ms slope, PSI bound, LEAN gate and 90 MiB ceiling passed')

if hasattr(budget, 'start'):
    rss[0] = 65 * m.MIB
    available[0] = m.TINT_START_KIB - 1
    budget = m.MemoryBudget(lambda: False)
    reserve = m.TINT_START_KIB - m.GROW_KIB - margin
    assert not budget.can_grow(reserve)
    available[0] += 1
    assert budget.can_grow(reserve)
    budget.growth_blocked_at = None
    available[0] = m.TINT_CANCEL_KIB
    changed = threading.Event()
    budget.start(changed.set)
    try:
        deadline = time.monotonic() + 1
        while budget.previous is None and time.monotonic() < deadline:
            time.sleep(.01)
        assert budget.previous is not None and not changed.is_set()
        available[0] -= 1
        assert changed.wait(1.2) and budget.level == 0
        assert m.TINT_ABORT_KIB == 44 * m.MIB
    finally:
        budget.stopped.set()
    print(f'Tint admission at {m.TINT_START_KIB // m.MIB} MiB and cancellation wake below 46 MiB passed')
