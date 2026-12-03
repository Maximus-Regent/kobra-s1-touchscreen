"""Exercise real Scanout against DRM that rejects all writes to busy pages."""
import ctypes
import errno
import mmap
import sys
import time
import unittest
from unittest.mock import patch

from cffi import FFI

sys.path.insert(0, sys.argv.pop(1))
import kms_display as kms


class Device:
    cma = 32 * 1024
    fail_third = False

    def __init__(self):
        self.trace = []
        self.pages = {}
        self.front = self.pending = None
        self.library = self
        self.fd = 9
        self.fail_wait = False
        self.before_wait = lambda: None

    def create_buffer(self):
        page = len(self.pages) + 1
        if page == 3 and self.fail_third:
            raise OSError(errno.ENOMEM, 'test third allocation')
        data = self.pages[page] = mmap.mmap(-1, kms.SIZE)
        return page, page, kms.STRIDE, data

    def remember_console(self):
        pass

    def queue(self, fb):
        assert self.pending is None and fb != self.front
        self.trace.append(('queue', fb))
        self.pending = fb
        self.flip_deadline = time.monotonic() + .5

    def wait(self):
        self.before_wait()
        if self.fail_wait:
            raise RuntimeError('test timed out')
        assert self.pending is not None
        self.front, self.pending = self.pending, None
        self.trace.append(('complete', self.front))
        return len(self.trace) * 13_120_000

    drain_events = wait

    def restore(self):
        self.trace.append(('restore', self.front))
        self.front = self.pending = None

    def drmModeRmFB(self, fd, fb):
        assert fb != self.front and fb != self.pending

    def close_handle(self, handle):
        pass


class GuardedFFI:
    def __init__(self):
        self.ffi = FFI()
        self.console = bytearray(b'\x11') * kms.SIZE
        self.scanout = None
        self.writes = []

    def __getattr__(self, name):
        return getattr(self.ffi, name)

    def memmove(self, dest, src, size):
        start = int(self.ffi.cast('uintptr_t', dest))
        if self.scanout is not None:
            device = self.scanout._device
            pages = [page for page, _ in self.scanout._pages]
            pages.extend(snapshot.page for snapshot in getattr(self.scanout, '_snapshots', ()))
            for page in pages:
                base = int(self.ffi.cast('uintptr_t', page.pixels))
                if base <= start < base + kms.SIZE:
                    assert page.fb_id not in (device.front, device.pending)
                    if hasattr(self.scanout, '_prepared'):
                        assert self.scanout._prepared is not page
                    self.writes.append(page.fb_id)
        self.ffi.memmove(dest, src, size)


class Ownership(unittest.TestCase):
    def setUp(self):
        self.ffi = GuardedFFI()

    def create(self, cma=32768, fail_third=False):
        Device.fail_third = fail_third
        with patch.object(kms, 'Display', Device), patch.object(kms, 'available_kib', return_value=90000), \
                patch.object(kms, 'cma_released_kib', return_value=cma), patch.object(kms.os, 'close'):
            scanout = kms.Scanout(self.ffi, self.ffi.console)
        self.ffi.scanout = scanout

        def close():
            with patch.object(kms.os, 'close'):
                scanout.close()

        self.addCleanup(close)
        return scanout

    def write(self, so, byte, offset=0, width=800, height=480, last=True):
        row = bytes([byte]) * (width * 4)

        def rotate(_, dst, w, h, _src_stride, dst_stride):
            for y in range(h):
                self.ffi.memmove(dst + y * dst_stride, row, len(row))

        so.write(rotate, None, offset, width, height, 0, last)

    def test_three_pages_and_partial_catchup(self):
        so = self.create()
        device = so._device
        self.write(so, 1)
        self.assertEqual(self.ffi.console[0], 0x11)
        so.drain_events()
        self.write(so, 2, 0, 1, 1)
        self.write(so, 3, 4, 1, 1, last=False)
        self.write(so, 4, 8, 1, 1)
        self.assertEqual(device.trace, [('queue', 1), ('complete', 1), ('queue', 2)])
        self.assertEqual(so._prepared.fb_id, 3)
        self.assertEqual(device.pages[3][:16], b'\x02'*4 + b'\x03'*4 + b'\x04'*4 + b'\x01'*4)
        so.drain_events()
        self.assertEqual(device.trace[-2:], [('complete', 2), ('queue', 3)])
        self.write(so, 5, 12, 1, 1)
        so.wait_idle()
        self.assertEqual(device.pages[device.front][:20],
                         b'\x02'*4 + b'\x03'*4 + b'\x04'*4 + b'\x05'*4 + b'\x01'*4)
        self.assertEqual(self.ffi.console[0], 0x11)
        with patch.object(kms.time, 'monotonic', return_value=so.service_deadline):
            so.service()
        self.assertEqual(self.ffi.console[:20], device.pages[device.front][:20])

    def test_two_page_fallback(self):
        so = self.create(cma=2000)
        self.assertEqual(len(so._pages), 2)
        self.write(so, 1)
        so.drain_events()
        self.write(so, 2)
        self.write(so, 3)
        self.assertEqual(so._device.trace[-2:], [('complete', 2), ('queue', 1)])

    def test_allocation_failure_falls_back_to_two(self):
        self.assertEqual(len(self.create(fail_third=True)._pages), 2)

    def test_producer_is_one_frame_ahead(self):
        so = self.create()
        trace = so._device.trace
        producer = self.producer(so)
        finished = []
        self.assertTrue(so.start_transition(producer, finished.append))
        self.assertFalse(so.start_transition(producer, finished.append))
        so.service()
        while so._pending is not None:
            so.drain_events()
            so.service()
        self.assertEqual(trace[:6], [('paint', 1), ('queue', 1), ('paint', 2), ('complete', 1),
                                     ('queue', 2), ('paint', 3)])
        self.assertEqual(producer.painted, [.25, .5, .75, 1.])
        self.assertEqual(finished, [True])

    def producer(self, so):
        ffi = self.ffi
        trace = so._device.trace

        class Producer:
            slots = 4
            painted = []

            def next_frame(self, t):
                page = so.begin_frame()
                trace.append(('paint', page.fb_id))
                ffi.memmove(page.pixels, b'\x42'*kms.SIZE, kms.SIZE)
                self.painted.append(t)
                return page

        return Producer()

    def test_transition_interrupt_replaces_prepared_frame(self):
        so = self.create()
        producer = self.producer(so)
        finished = []
        so.start_transition(producer, finished.append)
        so.service()
        so.finish_transition()
        so.service()
        self.assertEqual(producer.painted, [.25, .5, 1.])
        so.drain_events()
        self.assertEqual(finished, [])
        so.drain_events()
        self.assertEqual(finished, [True])

    def test_transition_retirement_calls_back_once(self):
        so = self.create()
        finished = []
        so.start_transition(self.producer(so), finished.append)
        so.service()
        with patch.object(kms.os, 'close'):
            so.close()
            so.close()
        self.assertEqual(finished, [False])

    def test_close_finishes_pending_without_presenting_prepared(self):
        so = self.create()
        device = so._device
        self.write(so, 1)
        so.drain_events()
        self.write(so, 2)
        self.write(so, 3)
        with patch.object(kms.os, 'close'):
            so.close()
        self.assertEqual(device.trace[-2:], [('complete', 2), ('restore', 2)])
        self.assertEqual(self.ffi.console[0], 2)

    def test_first_flip_timeout_preserves_console(self):
        so = self.create()
        so._device.fail_wait = True
        self.write(so, 1)
        with patch.object(kms.os, 'close'):
            so.close()
        self.assertEqual(self.ffi.console[0], 0x11)

    def test_startup_first_flip_preserves_every_boot_pixel(self):
        so = self.create()
        boot = bytes(self.ffi.console)

        def boot_is_still_visible():
            self.assertEqual(bytes(self.ffi.console), boot)

        so._device.before_wait = boot_is_still_visible
        self.write(so, 0x4f)
        boot_is_still_visible()
        so.wait_idle()
        boot_is_still_visible()
        with patch.object(kms.time, 'monotonic', return_value=so.service_deadline):
            so.service()
        self.assertEqual(self.ffi.console, b'\x4f' * kms.SIZE)

    @unittest.skipUnless(hasattr(kms, 'Snapshot'), 'L8 Instant-nav snapshot API')
    def test_snapshot_cut_pipelines_corrections_and_releases_snapshot(self):
        so = self.create()
        device = so._device
        mapping = device.pages[77] = mmap.mmap(-1, kms.SIZE)
        page = kms.Page(77, 177, kms.STRIDE, self.ffi.from_buffer('uint8_t[]', mapping))
        snapshot = kms.Snapshot(page, -1, mapping)
        so._snapshots.append(snapshot)
        self.ffi.memmove(page.pixels, b'\x55' * kms.SIZE, kms.SIZE)
        self.assertTrue(so.snapshot_writable(snapshot))
        self.assertTrue(so.present_snapshot(snapshot))
        self.assertFalse(so.snapshot_writable(snapshot))
        self.assertIsNone(so.try_begin_frame())
        self.write(so, 0x66, 0, 1, 1)
        self.assertEqual(device.trace, [('queue', 77)])
        so.collect_flip(ready=True)
        self.assertFalse(so.snapshot_writable(snapshot))
        self.assertEqual(device.trace, [('queue', 77), ('complete', 77), ('queue', 1)])
        self.write(so, 0x77, 4, 1, 1)
        so.wait_idle()
        self.assertTrue(so.snapshot_writable(snapshot))
        self.assertEqual(device.pages[device.front][:12], b'\x66'*4 + b'\x77'*4 + b'\x55'*4)


if __name__ == '__main__':
    unittest.main()
