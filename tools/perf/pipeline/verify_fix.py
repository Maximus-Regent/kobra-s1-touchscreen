"""Host checks for KMS recovery, page ownership, and thumbnail prewarm."""
import ast
from collections import OrderedDict
import hashlib
import mmap
import os
from pathlib import Path
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

import lvgl as lv
from PIL import Image

from fbdev_180 import DisplayPipeline
import kms_display as kms
from kms_restore import restore_console
from thumb_cache import ThumbnailCache, thumbnail_source
from turntable import Turntable


class Device:
    def __init__(self):
        self.buffers = []
        self.queued = []
        self.fd, self.writer = os.pipe()
        os.close(self.writer)
        self.library = SimpleNamespace(drmModeRmFB=Mock())
        self.restore = Mock()
        self.remember_console = Mock()
        self.wait = Mock(return_value=13_120_000)

    def create_buffer(self):
        index = len(self.buffers)
        buffer = mmap.mmap(-1, kms.SIZE)
        self.buffers.append(buffer)
        return 70 + index, index + 1, kms.STRIDE, buffer

    def queue(self, page):
        self.queued.append(page)
        self.flip_deadline = time.monotonic() + .5


def verify_display():
    ffi = lv.ffi
    fb0 = bytearray(b'\x12' * kms.SIZE)

    def paint(pixel, dest, width, height, _, pitch):
        for offset in range(0, height * pitch, pitch):
            ffi.buffer(dest + offset, 4 * width)[:] = bytes([pixel]) * (4 * width)

    with patch.object(kms, 'Display', Device), patch.object(kms, 'available_kib', return_value=100 * 1024):
        scanout = kms.Scanout(ffi, fb0)
        device = scanout._device
        assert all(buffer[:] == fb0 for buffer in device.buffers)
        scanout.write(paint, 0x34, 4, 2, 1, 8, False)
        assert fb0[4:12] == b'\x12' * 8
        scanout.write(paint, 0x56, 3200, 1, 1, 4, True)
        assert fb0[4:12] == b'\x34' * 8 and fb0[3200:3204] == b'\x56' * 4
        assert device.queued == [70] and device.wait.call_count == 0
        assert scanout.flip_deadline == device.flip_deadline
        scanout.write(paint, 0x78, 5600, 1, 1, 4, True)
        assert device.queued == [70, 71] and device.wait.call_count == 1
        assert device.buffers[1][4:12] == b'\x34' * 8
        assert device.buffers[1][3200:3204] == b'\x56' * 4
        assert device.buffers[0][5600:5604] == b'\x12' * 4

        page = scanout.begin_frame()
        assert page.fb_id == 70 and device.wait.call_count == 2
        shadow = scanout.shadow_ptr()
        ffi.buffer(shadow, kms.SIZE)[:] = b'\xab' * kms.SIZE
        ffi.memmove(page.pixels, shadow, kms.SIZE)
        assert scanout.submit(page, shadow_current=True) == 13_120_000
        assert scanout.flip_deadline is None
        assert fb0 == b'\xab' * kms.SIZE
        scanout.close()
        scanout.close()
        assert device.restore.call_count == 1

        for fault in ('mid-flush', 'present'):
            scanout = kms.Scanout(ffi, fb0)
            device = scanout._device
            screen, top, timer = Mock(), Mock(), Mock()
            pipeline = DisplayPipeline.__new__(DisplayPipeline)
            pipeline.scanout = scanout
            pipeline.lv = SimpleNamespace(ffi=ffi, screen_active=lambda: screen, layer_top=lambda: top)
            pipeline.display = SimpleNamespace(get_refr_timer=lambda: timer)
            pipeline._paused = pipeline._redraw = False
            pipeline.atomic, pipeline.mapping, pipeline._last_error = True, fb0, None
            if fault == 'mid-flush':
                scanout.write(paint, 0x11, 0, 2, 2, 8, False)
                pipeline._fallback(OSError('forced mid-flush error'))
            else:
                scanout.write(paint, 0x11, 0, 2, 2, 8, True)
                device.wait.side_effect = RuntimeError('forced missing event')
                pipeline.present()
            assert fb0[:8] == b'\x11' * 8 and fb0[3200:3208] == b'\x11' * 8
            assert fb0[8:16] == b'\xab' * 8
            assert pipeline.scanout is None and device.restore.call_count == 1
            assert not screen.invalidate.called
            assert pipeline.service()
            screen.invalidate.assert_called_once()
            top.invalidate.assert_called_once()
            timer.ready.assert_called_once()
            pipeline.retry()
            assert pipeline.scanout is None
            with patch('fbdev_180.time.monotonic', return_value=pipeline._retry_at + 1):
                pipeline.retry()
                assert pipeline.scanout is not None
            pipeline.close()

    with patch.object(kms, 'Display', Device), patch.object(kms, 'available_kib', side_effect=[70000, 61000]):
        try:
            kms.Scanout(lv.ffi, fb0)
        except RuntimeError as error:
            assert 'memory floor' in str(error)
        else:
            raise AssertionError('Maintained scanout below the memory floor')
    print('Both KMS pages seeded, ordered flips, shadow recovery, deferred full redraw, and 10 s retry')


def verify_recovery():
    device = kms.Display.__new__(kms.Display)
    device.original = kms.Crtc(crtc_id=66, buffer_id=73, width=800, height=480, mode_valid=1)
    device.connector = 70
    device.fd, writer = os.pipe()
    os.close(writer)
    device.read_crtc = Mock(side_effect=[kms.Crtc(crtc_id=66, buffer_id=0), device.original])
    device.library = SimpleNamespace(drmModeSetCrtc=Mock(return_value=0))
    with tempfile.TemporaryDirectory(dir='.') as directory:
        path = Path(directory) / 'fbcon'
        with patch.dict(os.environ, {'KOBRA_FBCON_STATE': str(path)}):
            device.remember_console()
            record = path.read_bytes()
            assert int.from_bytes(record[:4], 'little') == 70
            assert kms.Crtc.from_buffer_copy(record, 4).buffer_id == 73
            with patch('kms_restore.Display', return_value=device) as factory:
                restore_console()
                factory.assert_called_once_with(recovering=True)
    assert device.library.drmModeSetCrtc.call_args.args[1:5] == (66, 73, 0, 0)
    print('Recovery record restores the fbcon CRTC from a disabled plane')


def verify_loop():
    source = ast.parse(Path('main.py').read_text())
    app = next(item for item in source.body if isinstance(item, ast.ClassDef) and item.name == 'App')
    methods = [item for item in app.body if getattr(item, 'name', None) in ('run', 'show_bright_frame')]
    events = []
    namespace = {'_stop_requested': False}

    def wait(fds, _w, _e, timeout):
        events.append(('select', fds, timeout))
        if len(events) >= 6:
            namespace['_stop_requested'] = True
        return fds, [], []

    namespace.update(lv=SimpleNamespace(timer_handler=lambda: 13, refr_now=lambda _: events.append('refresh')),
                     select=SimpleNamespace(select=wait))
    exec(compile(ast.Module(body=methods, type_ignores=[]), 'main.py', 'exec'), namespace)
    display = SimpleNamespace(service=lambda: False, drm_fd=5,
                              present=lambda: events.append('present'), close=lambda: events.append('close'))
    state = SimpleNamespace(_wake_pending=True, disp=None, display_pipeline=display,
                            touch=SimpleNamespace(read=lambda: events.append('input')),
                            pointer=SimpleNamespace(error=None, fd=8, close=lambda: events.append('evdev-close')),
                            backlight=lambda value: events.append(value))
    state.show_bright_frame = lambda: namespace['show_bright_frame'](state)
    namespace['run'](state)
    assert events == ['refresh', 'present', 255, ('select', [8, 5], .013), 'input', 'present',
                      ('select', [8, 5], .013), 'close', 'evdev-close', 255], events
    print('Main loop selects both descriptors and restores KMS and brightness on exit')


def verify_thumbnails():
    lv.init()
    display = lv.display_create(800, 480)
    pixels = lv.ffi.new('uint8_t[]', kms.SIZE)
    display.set_buffers(pixels, None, kms.SIZE, lv.DISPLAY_RENDER_MODE.FULL)

    @lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(disp, _area, _pixels):
        lv._lvgl.lv_display_flush_ready(disp)

    display.set_flush_cb(flush)
    with tempfile.TemporaryDirectory(dir='.') as directory:
        path = Path(directory).resolve()
        small, big = str(path / 'small.png'), str(path / 'large.png')
        Image.new('RGBA', (200, 70), (0x35, 0x9a, 0xd7, 255)).save(small)
        Image.new('RGBA', (440, 180), (0xf4, 0xde, 0x03, 255)).save(big)
        metadata = dict(thumb=big, thumb_small=small, thumb_small_w=200, thumb_small_h=70)
        assert thumbnail_source(metadata, 194, 66)[0] == small
        assert thumbnail_source(metadata, 232, 70)[0] == big

        cache = ThumbnailCache(lv)
        screen = lv.screen_active()
        small_image = lv.image(screen)
        assert cache.apply(small_image, *thumbnail_source(metadata, 194, 66), 194, 66)
        assert not cache.entries
        with patch('thumb_cache.available_kib', return_value=71000):
            cache._pump(None)
            assert cache.worker is None and cache.pending is None
        cache._pump(None)
        cache.pending[1].result(1)
        cache._pump(None)
        entry = next(iter(cache.entries.values()))
        assert entry.users == 1
        assert cache.worker.submit(os.getpriority, os.PRIO_PROCESS, 0).result(1) == 19
        assert lv._lvgl.lv_image_get_src(small_image._pointer) == entry.source
        center = (33 * 194 + 97) * 4
        assert bytes(lv.ffi.buffer(entry.source.data + center, 4)) == b'\xd7\x9a\x35\xff'
        lv.refr_now(display)
        small_image.delete()
        assert entry.users == 0

        # A failed reservation leaves all entries alone.
        idle = entry
        live = SimpleNamespace(source=SimpleNamespace(data_size=6), users=1)
        trial = ThumbnailCache.__new__(ThumbnailCache)
        trial.lv = lv
        trial._reserve_warned = False
        trial.bytes = trial.byte_budget = idle.source.data_size + 6
        trial.entries = OrderedDict((('live', live), ('idle', idle)))
        assert not trial._reserve(idle.source.data_size + 1)
        assert list(trial.entries) == ['live', 'idle']
        assert trial._reserve(idle.source.data_size)
        assert list(trial.entries) == ['live'] and trial.bytes == 6
        cache.worker.shutdown()
    print('Native LVGL thumbnail source, decoded pixel, nice +19 worker, 72 MiB guard, and pinned LRU')


def verify_flush_ownership():
    display = lv.display_create(800, 480)
    display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    draw = lv.ffi.new('uint8_t[]', kms.SIZE)
    display.set_buffers(draw, None, kms.SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)
    expected = {'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'}

    class Sysfs:
        def __truediv__(self, key):
            return SimpleNamespace(read_text=lambda: expected[key])

    scanout = Mock()
    scanout.flip_deadline = None
    with tempfile.NamedTemporaryFile(dir='.') as fb0:
        fb0.truncate(kms.SIZE)
        with patch('fbdev_180.Path', return_value=Sysfs()), patch('fbdev_180.Scanout', return_value=scanout), \
                patch('fbdev_180.open', lambda *_args, **_kwargs: open(fb0.name, 'r+b'), create=True):
            pipeline = DisplayPipeline(lv, display, 800, 480)

    timer = display.get_refr_timer()._pointer
    assert pipeline.pause_flushes()
    lv.screen_active().invalidate()
    assert lv._lvgl.lv_timer_get_paused(timer), 'Invalidation restarted the transition refresh timer'
    pipeline.resume_flushes()
    assert pipeline.service()
    assert not lv._lvgl.lv_timer_get_paused(timer)
    pipeline.close()
    lv.ffi.release(pipeline.pixels)
    pipeline.mapping.close()
    print('Native LVGL invalidation waits while a transition owns scanout')


def verify_pack_replace():
    with tempfile.TemporaryDirectory(dir='.') as directory:
        path = Path(directory) / 'pack.raw'
        path.write_bytes(b'\xa0' * 32)
        pack = Turntable(lv, path, 2, 2, expected_frames=2)
        digest = hashlib.sha256(pack.data[:]).digest()
        staged = path.with_suffix('.tmp')
        staged.write_bytes(b'\xb0' * 32)
        staged.replace(path)
        assert hashlib.sha256(pack.data[:]).digest() == digest
        restored = Turntable(lv, path, 2, 2, expected_frames=2)
        assert restored.data[:] == b'\xb0' * 32
    print('An open turntable mmap keeps its original bytes across atomic replacement')


verify_display()
verify_recovery()
verify_loop()
verify_thumbnails()
verify_flush_ownership()
verify_pack_replace()
