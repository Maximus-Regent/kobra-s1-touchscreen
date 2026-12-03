"""Check the press-flip fence during native fades and slides.

(a) A press arriving at any point of a native transition, including after the
    endpoint flip is confirmed but before control returns, is rejected and
    the transition still finishes without waiting for the 0.5 s watchdog.
(b) After the native loop hands control back, submitted/completed flip
    counters agree, and the next normal frame's fence clears after one flip.
"""
import importlib.util
import os
from pathlib import Path
from threading import Thread
import time
from types import SimpleNamespace
from unittest.mock import patch

from cffi import FFI

spec = importlib.util.spec_from_file_location('fixture', Path(__file__).with_name('check-native-transitions.py'))
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)
kms = fixture.kms
from instant_nav import RailSnapshots  # noqa: E402
from ui_transition import CONTENT_WIDTH, FrameProducer, PERIOD_NS  # noqa: E402


def run(engine, effect, slots, *, press_at):
    ffi = FFI()
    scanout = kms.Scanout(ffi, bytearray(kms.SIZE))
    scanout._front = scanout._pages[0][0]
    incoming = ffi.new('uint8_t[]', bytes((17, 66, 213, 255)) * (kms.SIZE // 4))
    endpoint = kms.Page(9, 9, kms.STRIDE, incoming)
    producer = FrameProducer(engine, scanout.begin_frame, scanout.shadow_ptr(), incoming,
                             CONTENT_WIDTH, effect, False, endpoint=endpoint)
    producer.slots = slots
    producer.period_ns = 250_000_000  # The fixture confirms flips immediately.
    rail = SimpleNamespace(transition=producer, finished_press_us=None,
                           cancel=scanout.finish_transition)
    rejected = []

    def reject(us):
        return RailSnapshots.reject_press(rail, us)

    def finished(presented):
        assert presented and scanout._front is endpoint
        ffi.memmove(scanout.shadow_ptr(), incoming, kms.SIZE)
        scanout.mark_shadow_current(endpoint)
        rail.transition = None
        rail.finished_press_us = time.monotonic_ns() // 1000

    input_fd, notify = os.pipe()

    def press_during_flip(sequence):
        if press_at == 'middle' and sequence == 2:
            os.write(notify, b'p')

    thread = Thread(target=fixture.receive_flips, args=(scanout._device, endpoint.fb_id, []),
                    kwargs={'on_flip': press_during_flip})
    thread.start()
    started = time.monotonic()
    try:
        before = scanout.completed_flips
        assert scanout.start_transition(producer, finished, prime=True)
        scanout._transition.first_deadline = time.monotonic() + 1
        if press_at == 'start':
            os.write(notify, b'p')  # A touch is readable before the first flip.
            scanout.service_rail_transition(input_fd, -1)
            os.read(input_fd, 1)
            rejected.append(reject(time.monotonic_ns() // 1000))
        scanout.service_rail_transition(input_fd, -1, during_commit=True)
        if press_at == 'middle':
            assert scanout._transition is not None and scanout._front is not endpoint
            os.read(input_fd, 1)
            rejected.append(reject(time.monotonic_ns() // 1000))
        if press_at == 'commit':
            # Endpoint confirmed by native code, LVGL not yet resumed.
            assert scanout._transition is not None and scanout._front is endpoint
            rejected.append(reject(time.monotonic_ns() // 1000))
        while scanout._transition is not None:
            scanout.service_rail_transition(input_fd, -1)
            assert time.monotonic() - started < .4, 'transition waited for the flip watchdog'
        thread.join(1)
        assert not thread.is_alive()
        buffered = rail.finished_press_us - 1
        rejected.append(reject(buffered))  # A buffered press that began before the finish
        assert all(rejected), rejected
        assert rail.transition is None
        # (b) The native loop leaves no Python-owned flips behind.
        assert scanout._pending is None and scanout._prepared is None
        assert scanout.submitted_flips == scanout.completed_flips == before, (
            scanout.submitted_flips, scanout.completed_flips, before)
        # Next press frame: an ordinary LVGL page offered to KMS.
        page = scanout.begin_frame()
        flip_thread = Thread(target=fixture.receive_flips, args=(scanout._device, page.fb_id, []))
        flip_thread.start()
        scanout.submit(page, wait=False, shadow_current=False)
        fence = scanout.submitted_flips
        assert fence == scanout.completed_flips + 1
        t0 = time.monotonic()
        scanout.collect_flip()
        elapsed = time.monotonic() - t0
        flip_thread.join(1)
        assert scanout.completed_flips >= fence, 'press fence did not clear after its own flip'
        assert elapsed < 2 * PERIOD_NS / 1e9 + .05, elapsed
        assert not reject(time.monotonic_ns() // 1000), 'fresh press still rejected after finish'
    finally:
        thread.join(1)
        scanout.close()
        os.close(input_fd)
        os.close(notify)
    return len(rejected)


def main():
    with fixture.host_engine() as engine:
        with (patch.object(kms, 'Display', fixture.Display),
              patch.object(kms, 'available_kib', return_value=90000),
              patch.object(kms, 'cma_released_kib', return_value=32768),
              patch.object(kms, 'NATIVE_RAIL', True)):
            for effect, slots in (('fade', 17), ('slide', 7)):
                for press_at in ('start', 'middle', 'commit', 'none'):
                    run(engine, effect, slots, press_at=press_at)
    print('PASS', 'cases=8', 'presses rejected through native fade/slide incl. endpoint; flip fence consistent after handback')


if __name__ == '__main__':
    main()
