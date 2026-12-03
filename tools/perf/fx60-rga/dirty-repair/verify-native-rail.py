"""Check scanout ownership across native handoff, cancellation and deadline cut."""
import mmap
import errno
import os
from pathlib import Path
import sys
import threading
import time

from cffi import FFI


candidate = Path(sys.argv[1])
sys.path.insert(0, str(candidate))
os.environ['FX_RAIL_STRESS'] = 'native'
os.environ['FX_RAIL_DRIVER'] = str(candidate / 'artifacts/ui_transition.so')

import kms_display as kms
from r4_probe import install_drm
from types import SimpleNamespace
from ui_transition import CONTENT_WIDTH, PERIOD_NS, FrameProducer, Neon


class Device(kms.Display):
    def create_buffer(self):
        fb = 1 + len(self.pages)
        self.pages[fb] = mmap.mmap(-1, kms.SIZE)
        return fb, fb, kms.STRIDE, self.pages[fb]

    def remember_console(self):
        pass


kms.Display = install_drm(Device, SimpleNamespace(), threading.Event(), PERIOD_NS)
kms.available_kib = lambda: 90000
kms.cma_released_kib = lambda: 32768


def native_service(scanout):
    # The archived runner also prepares older app trees from before native fades.
    service = getattr(scanout, 'service_rail_transition', None)
    return service if service is not None else scanout.service_rail_slide


def exercise(case):
    ffi, engine = FFI(), Neon()
    scanout = kms.Scanout(ffi, bytearray(kms.SIZE))
    input_fd, notify = os.pipe()
    worker = None
    try:
        scanout.submit(scanout.begin_frame())
        color = bytes((17, 66, 213, 255))
        destination = ffi.new('uint8_t[]', color * (kms.SIZE // 4))
        producer = FrameProducer(engine, scanout.begin_frame, scanout.shadow_ptr(), destination,
                                 CONTENT_WIDTH, 'slide', False)
        slots = []
        completed = []

        def finished(presented):
            completed.append(presented)
            assert scanout._front is producer.final_page
            assert scanout._pending is None and scanout._prepared is None
            assert ffi.buffer(producer.final_page.pixels, kms.SIZE)[:] == ffi.buffer(destination, kms.SIZE)[:]

        scanout._report_native_rail_frames = lambda _, frames, n, end: slots.extend(
            frames[i].slot for i in range(n))
        assert scanout.start_transition(producer, finished, prime=True)
        assert scanout._pending is None, 'Native slide submitted before the handoff'
        if case == 'interrupt':
            worker = threading.Timer(.030, os.write, (notify, b'x'))
            worker.start()
            native_service(scanout)(input_fd, -1)
            assert not completed and slots and slots[-1] < 7
            assert os.read(input_fd, 1) == b'x', 'The native loop consumed an input report'
            assert scanout._device.selected == scanout._front.fb_id or scanout._pending is not None
            scanout.finish_transition()
        elif case == 'deadline':
            scanout._transition.first_deadline = time.monotonic() - 1
        else:
            os.write(notify, b'x')
            native_service(scanout)(input_fd, -1, during_commit=True)
            assert not slots and scanout._pending is None
            assert os.read(input_fd, 1) == b'x'
            native_service(scanout)(input_fd, -1, during_commit=True)
            assert not slots and not completed and scanout._front is producer.final_page
        native_service(scanout)(-1, -1)
        assert completed == [True] and not scanout.busy
        assert slots[-1] == 7
        if case == 'interrupt':
            assert 1 < len(slots) < 7
        else:
            assert slots == ([7] if case == 'deadline' else list(range(1, 8)))
    finally:
        if worker is not None:
            worker.cancel()
            worker.join()
        scanout.close()
        os.close(input_fd)
        os.close(notify)


exercise('interrupt')
exercise('deadline')
exercise('commit')
print('PASS native handoff preserves unread input, cancellation, RGB endpoint, deferred commit and first-submit watchdog')


def missing_event():
    ffi, engine = FFI(), Neon()
    scanout = kms.Scanout(ffi, bytearray(kms.SIZE))
    try:
        scanout.submit(scanout.begin_frame())
        front = scanout._front
        producer = FrameProducer(engine, scanout.begin_frame, scanout.shadow_ptr(),
                                 ffi.new('uint8_t[]', kms.SIZE), CONTENT_WIDTH, 'slide', False)
        completed = []
        assert scanout.start_transition(producer, completed.append, prime=True)
        driver = scanout._device
        os.write(driver.stop_write, b'x')
        driver.driver.join(1)
        try:
            native_service(scanout)(-1, -1)
        except OSError as error:
            assert error.errno == errno.ETIMEDOUT
        else:
            raise AssertionError('Native DRM loop accepted a missing completion')
        assert completed == [False] and scanout._front is front
        assert scanout._pending is not None and scanout._prepared is None
    finally:
        scanout.close()


missing_event()
print('PASS native lost-event watchdog retains the outstanding page and retires the transition once')
