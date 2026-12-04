#!/usr/bin/env python3
"""Exercise Home hero input, actual LVGL damage, and the decoder handoff during contact.

KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-hero-scrub.py
KOBRA_HERO_DIR can point to any compatible pack, including a 120-frame fixture.
"""
import ctypes as c
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import threading
import time
from unittest.mock import patch
import zlib

APP = Path(__file__).resolve().parents[2] / 'app'
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(APP)]

import lvgl as lv
import hero_codec
from boot_handoff import BootFrame
from hero3d import Hero3D, _FrameReader, _FrameStorage, _Pixels
from hero_layout import HOME_HERO_RECT
from turntable import FrameQueue


def widget_event(widget, callback, code):
    if '_callbacks' not in vars(widget):
        widget._callbacks = {}
    widget.add_event_cb(callback, code, None)


def check_native_codec():
    codec = hero_codec.library()
    if codec is None:
        assert not os.environ.get('KOBRA_HERO_CODEC_LIB'), 'could not load the requested host codec'
        return
    raw = bytearray(bytes(range(256)) * 400)
    encoded = hero_codec.encode_block(raw)
    target = c.create_string_buffer(len(raw))
    source = c.c_char_p(encoded)
    hero_codec.decode(source, len(encoded), target, len(raw))
    assert target.raw == raw
    checksum = zlib.crc32(encoded)
    hero_codec.verify_crc(encoded, checksum)
    corrupt = bytearray(encoded)
    corrupt[len(corrupt) // 2] ^= 1
    try:
        hero_codec.verify_crc(corrupt, checksum)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted a same-length LZ4 CRC mismatch')
    assert codec.kobra_lz4_decode(source, len(encoded) - 1, target, len(raw)) != 0
    assert codec.kobra_lz4_decode(source, len(encoded), target, len(raw) - 1) != 0
    check_frame_storage(raw, encoded, corrupt, checksum)

    w, h = 7, 7
    mask = bytearray((index * 13) % 53 for index in range(w * h))
    alpha = (c.c_uint8 * len(mask)).from_buffer(mask)
    rgba = c.create_string_buffer(w * h * 4)
    expected = _Pixels(w * h * 4)
    expected.view[3::4] = mask
    expected.add_tube_rim(mask, w, h, 0x110804)
    codec.kobra_expand_mask(rgba, alpha, w, h, 0x110804)
    assert rgba.raw == expected.view


def check_frame_storage(raw, encoded, corrupt, checksum):
    storage = _FrameStorage()
    base = storage.borrow(len(raw), storage.epoch)
    data = base.data
    other = storage.borrow(len(raw), storage.epoch)
    assert other.data is not data
    del base
    reused = storage.borrow(len(raw), storage.epoch)
    assert reused.data is data
    storage.shed()
    del reused, other
    assert storage.bytes == 0, 'an outstanding frame returned to a shed pool'

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        bundled = root / 'f000.lz4'
        bundled.write_bytes(encoded)
        baked = root / 'light_off' / 'f000.lz4'
        baked.parent.mkdir()
        crc = checksum.to_bytes(4, 'little')
        baked.write_bytes(encoded + crc)
        assets = SimpleNamespace(size=len(raw), frames=[([(bundled, len(encoded))], [(None, None)])],
                                 encoded_size=len(encoded), identity='fixture', compressed=True, codec='lz4',
                                 checksums=[(checksum,)], display_layers=None)
        reader = _FrameReader(assets, lambda: True)
        key = (0, False, 0x3778c2, root)
        with patch.object(hero_codec, 'verify_crc', wraps=hero_codec.verify_crc) as verified:
            first = reader(key)
            repeat = reader(key)
            assert first.baked and repeat.baked and repeat.base.view == raw
            assert verified.call_count == 2
            replacement = baked.with_suffix('.tmp')
            replacement.write_bytes(corrupt + crc)
            replacement.replace(baked)
            fallback = reader(key)
            assert fallback.error is None and not fallback.baked and fallback.base.view == raw
            assert verified.call_count == 4
            baked.unlink()
            bundled.write_bytes(corrupt)
            assert isinstance(reader(key).error, ValueError)


def check_contact_notify():
    entered, release, waiting, worker_read = (threading.Event() for _ in range(4))
    contact, demand = (0, False, None, None), (1, False, None, None)

    def decode(key):
        if key == contact:
            entered.set()
            assert release.wait(1)
        else:
            worker_read.set()
        return SimpleNamespace(key=key, error=None)

    frames = FrameQueue(decode, 0)
    thread = threading.Thread(target=frames.read_contact, args=(contact,))
    condition_wait = frames.changed.wait

    def wait(timeout=None):
        waiting.set()
        return condition_wait(timeout)

    with patch.object(frames.changed, 'wait', side_effect=wait):
        thread.start()
        try:
            assert entered.wait(1)
            frames.request(demand, contact, (), lambda _: False)
            assert waiting.wait(1), 'worker never waited for the contact read'
            release.set()
            assert worker_read.wait(1), 'worker was not woken when the contact read finished'
        finally:
            release.set()
            frames.cancel(close=True)
            thread.join(timeout=1)
            if frames.thread is not None:
                frames.thread.join(timeout=1)


def run():
    ffi, lib = lv.ffi, lv._lvgl
    lv.init()
    display = lv.display_create(800, 480)
    pixels = ffi.new('uint8_t[]', 800 * 480 * 4)
    display.set_buffers(pixels, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.PARTIAL)
    lib.lv_display_set_color_format(display._pointer, 0x11)
    areas = []

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(_display, area, _pixels):
        areas.append((area.x1, area.y1, area.x2, area.y2))
        lib.lv_display_flush_ready(_display)

    display.set_flush_cb(flush)
    touch = lv.indev_create()
    touch.set_type(lv.INDEV_TYPE.POINTER)
    touch.set_display(display)
    touch.get_read_timer().pause()
    x, y, pressed = 0, 0, False

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(_touch, data):
        data.point.x, data.point.y, data.state = x, y, pressed

    touch.set_read_cb(read)
    x0, y0, _, _ = HOME_HERO_RECT
    light = False
    cache_allowed = True
    with tempfile.TemporaryDirectory() as cache:
        ref_count = len(lv._objects)
        hero = Hero3D(APP, display, touch, lambda: light, lambda: True, lambda: False, cache,
                      widget_event=widget_event, delete_widgets=lambda widget: widget.delete(), can_cache=lambda: cache_allowed)
        assert len(lv._objects) == ref_count, 'Constructing the hero retained a binding reference'
        hero.set_color(0x3778c2)
        assert hero.attach_home(lv.screen_active())
        if os.environ.get('KOBRA_HERO_DISPLAY_LIB'):
            assert hero.set_display_status(('ready', 0, 0, None))
            if hero.shown.display is not None:
                assert hero.shows_display_status
        x, y = x0 + 35, y0 + 130
        tick = time.monotonic()

        def pump(seconds):
            nonlocal tick
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                elapsed_ms = int((time.monotonic() - tick) * 1000)
                if elapsed_ms > 0:
                    tick += elapsed_ms / 1000
                    lv.tick_inc(elapsed_ms)
                lv.timer_handler()
                time.sleep(.001)

        def wait_for(check, timeout=2):
            end = time.monotonic() + timeout
            while not check() and time.monotonic() < end:
                pump(.004)
            assert check(), (hero.phase, hero.frame, hero.position)

        pump(.035)
        areas.clear()
        real_decode = hero.frames.decode
        entered, release = threading.Event(), threading.Event()
        decode_threads = []

        def gated_decode(key):
            decode_threads.append(threading.get_ident())
            entered.set()
            if not release.wait(2):
                raise AssertionError('test did not release the decoder')
            return real_decode(key)

        hero.frames.decode = gated_decode
        light = True
        hero.update(hero.color, allow_intro=False)
        assert entered.wait(.5)
        assert decode_threads == [hero.frames.thread.ident]
        pressed = True
        touch.read()
        assert hero.pressed
        assert hero.frames.wanted == (), 'press started a speculative decode'
        x += 84
        touch.read()
        assert hero.frame == 0 and hero.position != 0
        # The same render pass must use the latest report even across a reversal.
        x -= 40
        touch.read()
        target = round(44 * (5 / 7) / hero.assets.step)
        pump(.025)
        assert hero.frame == 0 and decode_threads == [hero.frames.thread.ident]
        areas.clear()
        release.set()
        wait_for(lambda: hero.frame == target and hero.variant and areas)
        assert decode_threads == [hero.frames.thread.ident, threading.get_ident()]
        assert all(x0 <= left <= right < x0 + hero.assets.width and
                   y0 <= top <= bottom <= min(479, y0 + hero.assets.height - 1)
                   for left, top, right, bottom in areas), areas
        assert areas, 'LVGL never flushed the updated hero'
        wait_for(lambda: hero.timer is None)
        assert hero.pressed

        # Fresh movement produces a coast. A held finger releases without one.
        for _ in range(7):
            x += 18
            touch.read()
            pump(.011)
        before = hero.position
        pressed = False
        touch.read()
        assert hero.phase == 'coast'
        wait_for(lambda: hero.timer is None and hero.phase == 'idle')
        assert hero.position > before and hero.frame == round(hero.position) % hero.assets.count
        assert hero.frames.cache and hero.frames.cache_bytes <= hero.frames.max_bytes
        current = hero.shown
        cache_allowed = False
        hero.shed_frames()
        assert not hero.frames.cache and hero.shown is current

        pressed = True
        touch.read()
        x -= 42
        touch.read()
        pump(.10)
        pressed = False
        touch.read()
        assert hero.phase != 'coast'
        wait_for(lambda: hero.timer is None)
        assert not hero.frames.cache
        assert hero.frame
        wait_for(lambda: hero.timer is None)
        hero.return_due = 0
        hero.update(hero.color, allow_intro=True)
        assert hero.phase == 'return'
        wait_for(lambda: hero.frame == 0 and hero.timer is None, timeout=3)

        light = True
        hero.set_color(0x110804)
        hero.update(hero.color, allow_intro=False, front=True)
        wait_for(lambda: hero.frame == 0 and hero.variant and hero.shown.key[2] == 0x110804)
        assert hero.timer is None

        attempts = []

        def out_of_memory_once(key):
            attempts.append(time.perf_counter())
            if len(attempts) == 1:
                raise MemoryError('fixture OOM')
            return real_decode(key)

        hero.frames.decode = out_of_memory_once
        light = False
        hero.update(hero.color, allow_intro=False, front=True)
        wait_for(lambda: not hero.variant and hero.timer is None)
        assert hero.ok and len(attempts) == 2 and attempts[1] - attempts[0] >= .25

        # A receipt can reuse the live base or refer to a different boot pose.
        original = hero.shown
        for index in (hero.frame, (hero.frame + 1) % hero.assets.count):
            expected = original if index == original.key[0] else real_decode((index, False, None, None))
            digest = hashlib.sha256(expected.base.view).hexdigest()
            assert not hero.adopt_boot_frame(BootFrame(index, 0, '-', '0' * 64))
            assert hero.adopt_boot_frame(BootFrame(index, 0, '-', digest))
            assert hero.boot_frozen and not hero.shown.layers and hero.shown.display is None
            assert hero.shown.base.view == expected.base.view
            if index == original.key[0]:
                assert hero.shown.base is original.base
            hero.frames.decode = real_decode
            hero.release_boot_frame()
            wait_for(lambda: not hero.needs_live_frame and hero.timer is None)

        def unexpected(key):
            raise RuntimeError('fixture decoder failure')

        hero.frames.decode = unexpected
        light = True
        hero.update(hero.color, allow_intro=False, front=True)
        wait_for(lambda: not hero.ok)
        assert hero.timer is None and not hero.variant
        thread = hero.frames.thread
        hero.image.delete()
        assert hero.image is None
        thread.join(timeout=1)
        assert not thread.is_alive()


if __name__ == '__main__':
    check_native_codec()
    check_contact_notify()
    run()
    print('Home hero scrub, damage, coast, colour/light switch, boot receipts and memory shed passed')
