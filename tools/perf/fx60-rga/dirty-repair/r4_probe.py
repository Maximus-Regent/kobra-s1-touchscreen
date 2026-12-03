"""Drive the production native cadence path with a local DRM event fixture."""
import atexit
import ctypes as ct
import os
import socket
import struct
import subprocess
import sys
import threading
import time
from types import SimpleNamespace


stress = os.environ.get('FX_RAIL_STRESS')
gil_rows = []
arm_gil = None


def install_drm(default, probe, first_queued, period):
    if not stress:
        return default
    path = os.environ['FX_RAIL_DRIVER']
    driver = ct.CDLL(path)
    driver.fx_test_drm.argtypes = (ct.c_int, ct.c_int, ct.c_uint64, ct.POINTER(ct.c_uint32),
                                  ct.POINTER(ct.c_uint32))
    cores = sorted(os.sched_getaffinity(0))
    if stress == 'hog':
        if len(cores) < 2 or os.getpriority(os.PRIO_PROCESS, 0) != 0:
            raise RuntimeError('Hog fixture requires two available CPUs and host nice zero')
        os.sched_setaffinity(0, {cores[0]})
        hog = subprocess.Popen([sys.executable, '-I', '-S', '-c',
                                'import os; os.setpriority(os.PRIO_PROCESS, 0, 0)\nwhile True: pass'])

        def stop_hog():
            hog.terminate()
            hog.wait(timeout=5)

        atexit.register(stop_hog)
        if os.environ.get('FX_TEST_UI_NICE'):
            os.setpriority(os.PRIO_PROCESS, 0, int(os.environ['FX_TEST_UI_NICE']))
    if stress == 'gil':
        global arm_gil
        py_driver = ct.PyDLL(path)
        py_driver.fx_test_hold_gil.argtypes = (ct.POINTER(ct.c_uint64),)
        py_driver.fx_test_hold_gil.restype = None
        armed = threading.Event()
        arm_gil = armed.set

        def hold_gil():
            while True:
                armed.wait()
                armed.clear()
                time.sleep(.006)
                window = (ct.c_uint64 * 2)()
                py_driver.fx_test_hold_gil(window)
                gil_rows.append(list(window))

        threading.Thread(target=hold_gil, daemon=True, name='fx-20ms-gil').start()

    class NativeDrm(default):
        native_rail = True

        def __init__(self):
            reader, writer = socket.socketpair(type=socket.SOCK_DGRAM)
            self.fd = reader.detach()
            self.write_fd = writer.detach()
            os.set_blocking(self.fd, False)
            self.stop_read, self.stop_write = os.pipe()
            self.shown, self.extra = ct.c_uint32(), ct.c_uint32()
            self.original = SimpleNamespace(crtc_id=42)
            self.library = SimpleNamespace(drmModePageFlip=self.page_flip, drmModeRmFB=lambda *_: None)
            self.pages = {}
            self.error = None
            probe.device = self
            self.driver = threading.Thread(target=self.scanout, daemon=True, name='fx-drm-clock')
            self.driver.start()

        @property
        def selected(self):
            return self.shown.value

        def scanout(self):
            if len(cores) > 1:
                # A panel's hardware clock does not share the UI CPU or GIL.
                os.sched_setaffinity(0, {cores[-1]})
            self.error = driver.fx_test_drm(self.write_fd, self.stop_read, period, self.shown, self.extra)

        def page_flip(self, _fd, _crtc, fb, _flags, _pointer):
            assert fb in self.pages
            os.write(self.fd, struct.pack('=I', fb))
            first_queued.set()
            return 0

        def queue(self, fb):
            sent = time.monotonic_ns()
            super().queue(fb)
            if not hasattr(self, 'queue_ns') or self.queue_ns < sent:
                self.queue_ns = sent

        def restore(self):
            os.write(self.stop_write, b'x')
            self.driver.join(1)
            assert self.error == 0, self.error
            for fd in (self.stop_read, self.stop_write, self.write_fd):
                os.close(fd)

    return NativeDrm
