"""Exercise the native transition pump with DRM frames delivered over a local socket."""

import mmap
import os
from contextlib import contextmanager
from pathlib import Path
import socket
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time
from types import SimpleNamespace
from unittest.mock import patch

from cffi import FFI

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'app'))

import kms_display as kms
from ui_transition import CONTENT_WIDTH, FrameProducer, Neon, PERIOD_NS


class Display(kms.Display):
    next_fb = 1
    native_rail = True

    def __init__(self):
        reader, self.writer = socket.socketpair(type=socket.SOCK_DGRAM)
        self.fd = reader.detach()
        self.writer.settimeout(1)
        self.original = SimpleNamespace(crtc_id=1)
        self.library = SimpleNamespace(drmModeRmFB=lambda *_: 0)

    def remember_console(self):
        pass

    def create_buffer(self):
        fb = self.next_fb
        self.next_fb += 1
        return fb, fb, kms.STRIDE, mmap.mmap(-1, kms.SIZE)

    def queue(self, fb_id):
        self.queue_ns = time.monotonic_ns()
        os.write(self.fd, struct.pack('=I', fb_id))
        self.queue_return_ns = time.monotonic_ns()
        self.flip_deadline = time.monotonic() + .5

    def restore(self):
        self.writer.close()


def receive_flips(device, endpoint, shown, *, delay=False, on_flip=None):
    sequence = 0
    while True:
        fb, = struct.unpack('=I', device.writer.recv(4))
        if delay and sequence == 1:
            time.sleep(3 * PERIOD_NS / 1e9)
        sequence += 1
        shown.append(fb)
        seconds, ns = divmod(time.monotonic_ns(), 10**9)
        device.writer.send(struct.pack('=8I', 2, 32, 0, 0, seconds, ns // 1000, sequence, 1))
        if on_flip is not None:
            on_flip(sequence)
        if fb == endpoint:
            return


def exercise(engine, effect, slots, *, deadline=False, delay=False, wake=False):
    ffi = FFI()
    scanout = kms.Scanout(ffi, bytearray(kms.SIZE))
    scanout._front = scanout._pages[0][0]
    color = bytes((17, 66, 213, 255))
    incoming = ffi.new('uint8_t[]', color * (kms.SIZE // 4))
    endpoint = kms.Page(9, 9, kms.STRIDE, incoming)
    producer = FrameProducer(engine, scanout.begin_frame, scanout.shadow_ptr(),
                             incoming, CONTENT_WIDTH, effect, False, endpoint=endpoint)
    producer.slots = slots
    if not delay:
        producer.period_ns = 250_000_000  # This fixture delivers normal flips immediately.
    input_fd, notify = os.pipe()
    completions, offered, frames = [], [], []

    def finished(presented):
        completions.append(presented)
        assert scanout._front is producer.final_page is endpoint
        assert scanout._prepared is None and scanout._pending is None
        ffi.memmove(scanout.shadow_ptr(), incoming, kms.SIZE)
        scanout.mark_shadow_current(endpoint)

    def report(_transition, batch, count, _endpoint):
        frames.extend(frame.slot for frame in batch[0:count])

    scanout._report_native_rail_frames = report
    thread = Thread(target=receive_flips, args=(scanout._device, endpoint.fb_id, offered),
                    kwargs={'delay': delay})
    thread.start()
    try:
        assert scanout.start_transition(producer, finished, prime=True)
        assert scanout._pending is None
        scanout._transition.first_deadline = time.monotonic() + 1
        if deadline:
            scanout._transition.first_deadline = time.monotonic() - 1
        if wake:
            os.write(notify, b'x')
            scanout.service_rail_transition(-1, input_fd)
            assert not offered and scanout._pending is None
            assert os.read(input_fd, 1) == b'x'
            scanout.finish_transition()
        scanout.service_rail_transition(-1, -1, during_commit=True)
        assert not completions and not frames
        scanout.service_rail_transition(-1, -1)
        thread.join(1)
        assert not thread.is_alive()
        assert completions == [True] and not scanout.busy
        assert offered[-1] == endpoint.fb_id and endpoint.fb_id not in offered[:-1]
        assert all(a != b for a, b in zip(offered, offered[1:]))
        assert ffi.buffer(scanout.shadow_ptr(), kms.SIZE)[:] == ffi.buffer(incoming, kms.SIZE)[:]
        # An imported endpoint is a valid mirror source once its shadow is published.
        with patch.object(kms.time, 'monotonic', return_value=scanout.service_deadline):
            scanout.service()
        assert ffi.buffer(scanout._fb0, kms.SIZE)[:] == ffi.buffer(incoming, kms.SIZE)[:]
        if deadline or wake:
            assert frames == [slots]
        elif delay:
            assert frames[:2] == [1, 2] and frames[-1] == slots
            assert any(b - a > 1 for a, b in zip(frames, frames[1:]))
        else:
            assert frames == list(range(1, slots + 1)), frames
    finally:
        thread.join(1)
        scanout.close()
        os.close(input_fd)
        os.close(notify)


def exercise_console():
    ffi = FFI()
    console = bytearray(kms.SIZE)
    touching = False
    scanout = kms.Scanout(ffi, console, touching=lambda: touching)
    def write(offset, width, height, value, *, confirm=True):
        page = scanout.begin_frame()
        pixels = ffi.new('uint8_t[]', bytes([value]) * (width * height * 4))

        def rotate(src, dst, w, h, src_pitch, dst_pitch):
            assert w == width and h == height and src_pitch == w * 4
            assert h == 1 or src_pitch == dst_pitch
            ffi.memmove(dst, src, w * h * 4)

        scanout.write(rotate, pixels, offset, width, height, width * 4, last=True)
        if not confirm:
            return page
        receiver = Thread(target=receive_flips, args=(scanout._device, page.fb_id, []))
        receiver.start()
        try:
            scanout.collect_flip()
        finally:
            receiver.join(1)
        assert not receiver.is_alive()

    def mirror_when_idle():
        deadline = scanout.service_deadline
        assert deadline is not None
        with patch.object(kms.time, 'monotonic', return_value=deadline):
            scanout.service()

    try:
        write(0, 800, 480, 1)
        mirror_when_idle()
        assert console == b'\x01' * kms.SIZE
        for n, offset in enumerate(range(kms.STRIDE, 12 * kms.STRIDE, kms.STRIDE), 2):
            before = time.monotonic()
            write(offset, 16, 1, n)
            deadline = scanout.service_deadline
            assert before + kms.MIRROR_IDLE <= deadline <= time.monotonic() + kms.MIRROR_IDLE
            with patch.object(scanout, '_copy', wraps=scanout._copy) as copy:
                with patch.object(kms.time, 'monotonic', return_value=deadline - .001):
                    scanout.service()
                copy.assert_not_called()
                mirror_when_idle()
            copy.assert_called_once_with(scanout._fb0, offset, 16, 1)
            assert console == ffi.buffer(scanout._front.pixels, kms.SIZE)[:]
        # Sustained 4 Hz updates keep resetting the quiet interval. The
        # maximum-age deadline must still publish the confirmed damage.
        expected = bytes(console)
        now = time.monotonic()
        ticks_since_mirror = 0
        forced_mirrors = 0
        with patch.object(kms.time, 'monotonic', side_effect=lambda: now):
            for tick in range(1, 49):
                now += .25
                write((20 + tick) * kms.STRIDE, 16, 1, 20 + tick)
                ticks_since_mirror += 1
                if tick == 1:
                    with patch.object(scanout, '_transition', object()):
                        scanout._mirror_front()
                    assert console == expected
                    scanout._schedule_mirror(idle=True)
                scanout.service()
                if console != expected:
                    assert console == ffi.buffer(scanout._front.pixels, kms.SIZE)[:]
                    expected = bytes(console)
                    ticks_since_mirror = 0
                    forced_mirrors += 1
                assert ticks_since_mirror * .25 <= 2.5, 'Continuous updates starved the console mirror'
        assert forced_mirrors >= 5

        touching = True
        with patch.object(kms.time, 'monotonic', side_effect=lambda: now):
            cap = now + .25 + 10
            for row in range(1, 13):
                now += .25
                write(row * kms.STRIDE, 16, 1, 100 + row)
                assert scanout.service_deadline == cap
                scanout.service()
                assert console == expected, 'Mirrored into fb0 during an ordinary drag'
            assert scanout._mirror_at < now
            touching = False
            assert scanout.service_deadline < now
            scanout.service()
            expected = bytes(console)
            assert expected == ffi.buffer(scanout._front.pixels, kms.SIZE)[:]
            assert scanout.service_deadline is None

            touching = object()
            write(0, 16, 1, 120)
            assert scanout.service_deadline == now + 10
            now += 9.75
            # A fresh contact gets a full grace period even with old dirty pixels.
            touching = object()
            assert scanout.service_deadline == now + 10
            for row in range(1, 40):
                now += .25
                write(row * kms.STRIDE, 16, 1, 120 + row)
                scanout.service()
                assert console == expected
            now += .25
            write(40 * kms.STRIDE, 16, 1, 160, confirm=False)
            prepared = write(41 * kms.STRIDE, 16, 1, 161, confirm=False)
            assert console == expected and scanout._front is not prepared
            receiver = Thread(target=receive_flips, args=(scanout._device, prepared.fb_id, []))
            receiver.start()
            try:
                scanout.service()
                assert scanout._front is prepared and not scanout.busy
                expected = bytes(console)
                assert expected == ffi.buffer(prepared.pixels, kms.SIZE)[:]
                assert scanout.service_deadline is None
            finally:
                receiver.join(1)
            assert not receiver.is_alive()
            touching = False

        other = next(page for page, _ in scanout._pages if page is not scanout._front)
        scanout._pending = other
        ffi.buffer(other.pixels, kms.SIZE)[:] = b'\x02' * kms.SIZE
        scanout._record_damage(other, [kms.FULL_FRAME], shadow_current=False)
        scanout._complete(time.monotonic_ns())
        mirror_when_idle()
        assert scanout.service_deadline is None
        assert console == expected, 'Live mirroring read back the dumb page'
    finally:
        scanout.close()
    assert console == b'\x02' * kms.SIZE, 'Shutdown failed to restore the confirmed front'


def exercise_partial_damage():
    ffi = FFI()
    scanout = kms.Scanout(ffi, bytearray(kms.SIZE), rotate_xrgb180=True)
    scanout._front = scanout._pages[0][0]
    target = ffi.new('uint8_t[]', kms.SIZE)
    shadow = bytes(range(256)) * (kms.SIZE // 256)
    try:
        assert scanout._copy_damage is not None
        ffi.memmove(scanout.shadow_ptr(), shadow, kms.SIZE)
        x, y, width, height = 103, 45, 337, 428
        offset = y * kms.STRIDE + x * 4
        scanout._copy(target, offset, width, height)
        expected = bytearray(kms.SIZE)
        for row in range(offset, offset + height * kms.STRIDE, kms.STRIDE):
            expected[row:row + width * 4] = shadow[row:row + width * 4]
        assert ffi.buffer(target, kms.SIZE)[:] == expected

        # A packed damage area can arrive with padding on each source row.
        pitch = (width + 3) * 4
        source = bytes((i * 47) % 251 for i in range(pitch * height))
        pixels = ffi.new('uint8_t[]', source)
        rotated = bytearray(shadow)
        for y in range(height):
            row = offset + y * kms.STRIDE
            src = (height - y - 1) * pitch
            for x in range(width):
                start = src + (width - x - 1) * 4
                rotated[row + x * 4:row + (x + 1) * 4] = source[start:start + 4]
        assert scanout._rotate_damage is not None
        writable = scanout.begin_frame()
        scanout.write(None, pixels, offset, width, height, pitch, last=False)
        assert ffi.buffer(writable.pixels, kms.SIZE)[:] == rotated
        assert ffi.buffer(scanout.shadow_ptr(), kms.SIZE)[:] == rotated
    finally:
        scanout.close()


@contextmanager
def host_engine():
    with TemporaryDirectory() as directory:
        fixture = Path(directory)
        artifacts = fixture / 'artifacts'
        artifacts.mkdir()
        source = ROOT / 'native/ui_transition/ui_transition_rows.c'
        subprocess.run(['cc', '-O3', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', '-DFX_TEST_DRM',
                        source, '-o', artifacts / 'ui_transition.so'], check=True)
        functions = kms._damage_functions(artifacts / 'ui_transition.so')
        with (patch('ui_transition.Path', return_value=fixture / 'ui_transition.py'),
              patch.object(kms, '_damage_functions', return_value=functions)):
            yield Neon()


def main():
    with host_engine() as engine:
        with (patch.object(kms, 'Display', Display),
              patch.object(kms, 'available_kib', return_value=90000),
              patch.object(kms, 'cma_released_kib', return_value=32768),
              patch.object(kms, 'NATIVE_RAIL', True)):
            exercise_console()
            exercise_partial_damage()
            with (patch.object(kms, '_damage_functions', return_value=(None, None)),
                  patch.object(kms.logging.getLogger(kms.__name__), 'warning') as fallback_warning):
                exercise_console()
                exercise_console()
            fallback_warning.assert_called_once()
            exercise(engine, 'slide', 7)
            exercise(engine, 'slide', 6)
            exercise(engine, 'fade', 17)
            exercise(engine, 'fade', 17, delay=True)
            exercise(engine, 'fade', 17, deadline=True)
            exercise(engine, 'fade', 17, wake=True)
    print('PASS six- and seven-slot slides, native fade, late fade, deadline cut, wake cancellation, partial damage and boot/shutdown mirror')


if __name__ == '__main__':
    main()
