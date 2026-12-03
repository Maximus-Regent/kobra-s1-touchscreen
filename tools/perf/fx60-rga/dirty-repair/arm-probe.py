"""Run the same native LVGL smoke probe against the ARM build under QEMU."""
import ctypes as ct
import sys
import time


for library in sys.argv[1:-1]:
    ct.CDLL(library, mode=ct.RTLD_GLOBAL)
probe = ct.CDLL(sys.argv[-1])
assert probe.probe_init()
probe.probe_sample.argtypes = ct.c_uint, ct.c_bool, ct.c_uint

for clipped, labels in ((False, 2), (True, 2), (False, 4), (True, 4)):
    timings = []
    for i in range(100):
        start = time.monotonic_ns()
        assert probe.probe_sample(i, clipped, labels), (clipped, labels, i)
        elapsed = (time.monotonic_ns() - start) / 1e6
        assert probe.probe_rgb_equal(), (clipped, labels, i)
        if i >= 4:
            timings.append(elapsed)
    timings.sort()
    p95 = timings[(len(timings) * 95 + 99) // 100 - 1]
    median = (timings[len(timings) // 2 - 1] + timings[len(timings) // 2]) / 2
    print(f'QEMU {"clipped" if clipped else "full"}, {labels} labels: 100/100 exact RGB, '
          f'p50={median:.3f} ms p95={p95:.3f} ms')
