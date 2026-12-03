"""Play the same rotated Home/Files endpoints through both Scanout paths."""
import ctypes as ct
import json
import mmap
import os
from pathlib import Path
import select
import signal
import sys
import time

from cffi import FFI
from kms_display import Display, Scanout, SIZE
from panel_probe import Probe, memory


def stop(signum, _frame):
    raise SystemExit(128 + signum)


def main(arm, snapshots, count):
    ffi = FFI()
    compose = ct.CDLL(str(Path(__file__).with_name('libinstant_fx.so').resolve())).instant_fx_frame
    compose.argtypes = [ct.c_void_p] * 3 + [ct.c_uint] * 3
    compose.restype = None
    queue = Display.queue
    queued = []

    def record_queue(self, fb_id):
        start, cpu = time.monotonic_ns(), time.thread_time_ns()
        queue(self, fb_id)
        queued.append((start, time.thread_time_ns() - cpu))

    Display.queue = record_queue
    frame = {tab: (snapshots / f'{tab}.raw').read_bytes() for tab in ('Home', 'Files')}
    with open('/dev/fb0', 'r+b', buffering=0) as console, mmap.mmap(console.fileno(), SIZE) as mapped:
        scanout = Scanout(ffi, mapped)
        try:
            probe = Probe()
            try:
                run(arm, count, ffi, compose, scanout, probe, frame, queued)
            finally:
                os.close(probe.fd)
        finally:
            scanout.close()


def run(arm, count, ffi, compose, scanout, probe, frames, queued):
    class Producer:
        slots = 22

        def __init__(self, src, dst):
            self.src, self.dst = src, dst
            self.reverse = dst == 'Home'

        def next_frame(self, t):
            page = scanout.begin_frame()
            if t == 1.0:
                ffi.memmove(page.pixels, frames[self.dst], SIZE)
            else:
                shift = round(696 * (1 - (1 - t) ** 3))
                compose(int(ffi.cast('uintptr_t', page.pixels)), frames[self.src], frames[self.dst],
                        1, shift, int(self.reverse))
            return page

    previous = 'Home'
    slots_ns = 1e9 / 76.22
    idle_arm = arm not in ('A1', 'A2', 'B1', 'B2')
    for turn in range(count):
        stats = memory()
        target = 'Files' if previous == 'Home' else 'Home'
        producer = Producer(previous, target)
        pipelined = hasattr(scanout, 'start_transition')
        queued.clear()
        completed = []
        # Endpoints are already rotated RP captures. There is no seed flip.
        start, cpu = time.monotonic_ns(), time.thread_time_ns()
        if pipelined:
            outcomes = []
            ffi.memmove(scanout.shadow_ptr(), frames[target], SIZE)
            assert scanout.start_transition(producer, outcomes.append)
            while not outcomes:
                scanout.service()
                if outcomes:
                    break
                ready = select.select([scanout.drm_fd], [], [], .5)[0]
                if ready and (done := scanout.drain_events()) is not None:
                    completed.append(done)
                elif not ready:
                    raise RuntimeError('DRM slide timeout')
            assert outcomes == [True]
        else:
            for slot in range(1, producer.slots + 1):
                page = producer.next_frame(slot / producer.slots)
                final = slot == producer.slots
                if final:
                    ffi.memmove(scanout.shadow_ptr(), frames[target], SIZE)
                completed.append(scanout.submit(page, shadow_current=final))
        cpu = time.thread_time_ns() - cpu
        assert len(queued) == len(completed) == producer.slots
        shown = probe._map(probe.current())
        expected = frames[target]
        assert all(shown[offset:offset + 4] == expected[offset:offset + 4]
                   for offset in range(0, SIZE, 4 * 997)), 'Final scanout pixels differ'
        misses = sum(max(0, round((b - a) / slots_ns) - 1) for a, b in zip(completed, completed[1:]))
        print(json.dumps(dict(arm=arm, run=turn, slots=len(completed), target=target,
                              missed=misses, wall_first_ms=(completed[0] - start) / 1e6,
                              cpu_ms_per_frame=cpu / len(completed) / 1e6,
                              event_ns=completed, queue=queued, **stats)), flush=True)
        previous = target
        time.sleep(.52 if idle_arm else .12)
    if idle_arm:
        scanout.service()
        irq = irq37()
        start = time.monotonic()
        time.sleep(6)
        print(json.dumps(dict(arm=arm, idle_irq=irq37() - irq,
                              idle_s=time.monotonic() - start)), flush=True)


def irq37():
    for line in Path('/proc/interrupts').read_text().splitlines():
        if line.strip().startswith('37:'):
            return int(line.split()[1])
    raise RuntimeError('VOP IRQ 37 was not found')


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    main(sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]))
