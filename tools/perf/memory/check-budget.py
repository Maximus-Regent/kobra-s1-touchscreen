"""Measure each budget change in a fresh host process using actual app classes."""
import ctypes as ct
import hashlib
import json
import logging.handlers
import mmap
import os
from pathlib import Path
import random
import sys
import tempfile
import tracemalloc
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace as NS
from unittest.mock import patch

from profile_memory import values


ROLLUP = Path('/proc/self/smaps_rollup')


def sample(**details):
    return {'memory_kib': values(ROLLUP), **details}


def snapshots():
    from cffi import FFI
    import kms_display as kms

    from instant_nav import Entry, RailSnapshots
    from kms_display import Page, Scanout, SIZE, STRIDE, Snapshot

    ffi = FFI()
    freed, closed = [], []

    def rm_fb(_fd, fb_id):
        freed.append(fb_id)
        return 0

    backend = Scanout.__new__(Scanout)
    backend._ffi = ffi
    backend._device = NS(fd=-1, library=NS(drmModeRmFB=rm_fb), close_handle=closed.append)
    backend._front = backend._pending = backend._transition = None
    backend._writable = backend._prepared = None
    backend._snapshots = []
    rail = RailSnapshots.__new__(RailSnapshots)
    rail.backend = backend
    rail.pipeline = NS(scanout=backend)
    rail.transition = None
    rail.entries = {}
    start = sample()
    for index, name in enumerate(('home', 'files', 'filament', 'controls', 'settings')):
        fd = os.memfd_create(f'host-cma-{name}')
        os.ftruncate(fd, SIZE)
        data = mmap.mmap(fd, SIZE)
        data[:] = bytes([index + 1]) * SIZE
        pixels = ffi.from_buffer('uint8_t[]', data)
        snapshot = Snapshot(Page(index + 1, index + 1, STRIDE, pixels), fd, data)
        backend._snapshots.append(snapshot)
        entry = Entry(snapshot)
        entry.screen = NS(key=('browse', name))
        if hasattr(entry, 'dirty'):
            entry.dirty = index == 0
        if index == 0:
            entry.screen = None
        rail.entries['browse', name] = entry
    front = backend._snapshots[2]
    backend._front = front.page
    digest = hashlib.sha256(ffi.buffer(front.pixels)).hexdigest()
    warm = sample(pages=len(rail.entries))
    if hasattr(rail, 'shed_snapshots'):
        backend._pending = backend._snapshots[3].page
        assert not rail.shed_snapshots()
        assert not freed, 'pending frame owns its pages'
        backend._pending = None
        rail.transition = object()
        assert not rail.shed_snapshots()
        assert not freed, 'transition endpoint must survive to its completion'
        rail.transition = None
        backend._writable = backend._snapshots[3].page
        assert not rail.shed_snapshots()
        assert not freed, 'LVGL flush is writing a page'
        backend._writable = None
        assert rail.shed_snapshots()
        assert len(rail.entries) == 1 and backend._snapshots == [front]
        assert freed == closed == [1, 2, 4, 5]
        assert all(handle == 3 for handle in (s.page.handle for s in backend._snapshots))
        with patch.object(kms, 'memory_fields', return_value={'MemAvailable': 65 * 1024, 'CmaReleased': 32 * 1024}), \
                patch.object(kms.os, 'open', side_effect=AssertionError('reached DMA allocation under pressure')):
            try:
                backend.allocate_snapshot()
            except OSError:
                pass
            else:
                raise AssertionError('expected snapshot admission to decline')
    assert hashlib.sha256(ffi.buffer(front.pixels)).hexdigest() == digest
    return {'start': start, 'warm': warm, 'pressure': sample(pages=len(rail.entries), front_digest=digest)}


def display(lv):
    lv.init()
    result = lv.display_create(800, 480)
    pixels = lv.ffi.new('uint8_t[]', 800 * 480 * 4)
    result.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    result.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
    return result, pixels


def thumbnails():
    import lvgl as lv
    import thumb_cache as t

    display(lv)
    pinned = []
    with tempfile.TemporaryDirectory(prefix='budget-thumbs-') as temporary:
        directory = Path(temporary)
        cache = t.ThumbnailCache(lv)
        files = t.FilesThumbnailWindow(temporary, lambda: True, cache)
        start = sample()
        for index in range(8):
            size = 256 * 256 * 4
            with (directory / f'preview{index}').open('w+b') as output:
                output.truncate(size)
                backing = mmap.mmap(output.fileno(), size)
            backing[:] = bytes([index + 1]) * size
            pixels = lv.ffi.from_buffer('uint8_t[]', backing)
            source = t.image_descriptor(lv, pixels, 256, 256, lv.COLOR_FORMAT.ARGB8888)
            cache.entries[index] = NS(pixels=pixels, source=source, users=int(index < 2))
            cache.bytes += size
            if index < 2:
                pinned.append((pixels, backing))
        cache._canvas_pixels = pixels
        for index in range(18):
            raw = directory / t.files_cache_name(index)
            raw.write_bytes(bytes([index + 1]) * t.PIXEL_BYTES)
            files.ready[index] = t.map_pixels(raw)
            assert files.ready[index][0] == index + 1
        visible = set(range(t.FILES_PAGE_SIZE))
        current = [file for key, file in files.ready.items() if key in visible]
        warm = sample(preview_bytes=cache.bytes, file_tiles=len(files.ready))
        with patch.object(t, 'available_kib', return_value=65 * 1024):
            files._check_memory(visible)
        if hasattr(cache, 'shed_unpinned'):
            cache.shed_unpinned()
            assert cache.bytes == 2 * size and set(cache.entries) == {0, 1}
            assert files.ready.keys() == visible and not files.allow_read_ahead
            for available in (32, 40, 66, 69):
                with patch.object(t, 'available_kib', return_value=available * 1024):
                    files._check_memory(visible)
                    assert not files.allow_read_ahead
            with patch.object(t, 'available_kib', return_value=70 * 1024):
                files._check_memory(visible)
                assert files.allow_read_ahead
        digest = hashlib.sha256()
        for pixels, backing in pinned:
            assert lv.ffi.buffer(pixels)[:] == backing[:]
            digest.update(backing)
        for pixels in current:
            digest.update(pixels)
        pressure = sample(preview_bytes=cache.bytes, file_tiles=len(files.ready), visible_digest=digest.hexdigest())
        if hasattr(files, 'set_lean'):
            with patch.object(t, 'available_kib', return_value=90 * 1024):
                files.ready[6] = t.map_pixels(directory / t.files_cache_name(6))
                files.set_lean(True)
                assert not files.allow_read_ahead and files._retry_at == 0.0
                files._check_memory(visible)
                assert files.ready.keys() == visible
                files._check_memory(set())
                assert not files.ready and all(pixels[0] for pixels in current)
                files.set_lean(False)
                assert files.allow_read_ahead
                # A conversion admitted in RICH can finish after the flag flips.
                # Return the visible tile, but skip its flash write.
                raw = bytes(t.PIXEL_BYTES)
                def switch_during_convert(*_args, **_kwargs):
                    files.set_lean(True)
                    return raw

                decoder = NS(decode_path=lambda _path: (None, t.WIDTH, t.HEIGHT))
                with patch.object(cache, 'decoder', decoder), patch.object(t, 'convert', switch_during_convert), \
                        patch.object(files, '_store', side_effect=AssertionError('LEAN wrote a raw tile')):
                    assert files._load(99, 'visible-source.png', persist=True, visible=lambda: True) is raw
        return {'start': start, 'warm': warm, 'pressure': pressure}


def ace(pack):
    import lvgl as lv
    import ace_widget

    with patch.object(logging.handlers, 'RotatingFileHandler', return_value=logging.StreamHandler()):
        from main import widget_event, delete_widgets

    screen, frame = display(lv)
    root = lv.obj(None)
    lv.screen_load(root)
    widget = ace_widget.AceWidget(root, 104, 72, pack, widget_event=widget_event, delete_widgets=delete_widgets)
    assert widget._pack is not None
    cold_samples = []

    class ObserveFFI:
        def __getattr__(self, name):
            return getattr(lv.ffi, name)

        def from_buffer(self, type_name, data):
            if len(data) == ace_widget.STRIDE * ace_widget.HEIGHT:
                cold_samples.append(sample(traced_peak_bytes=tracemalloc.get_traced_memory()[1]))
            return lv.ffi.from_buffer(type_name, data)

    trim = ct.CDLL(None).malloc_trim
    trim.argtypes = (ct.c_size_t,)
    trim(0)
    start = sample()
    colours = (0xFFFFFF, 0x9EA6B4, 0x212721, 0xA442EB)
    # Warm the native codec, then observe staging before the canvas draws.
    with patch.object(ace_widget, 'ffi', ObserveFFI()):
        tracemalloc.start()
        try:
            assert widget.set_state(colours, 1, 0xFFFFFF)
        finally:
            tracemalloc.stop()
    assert len(cold_samples) == 1
    digest = hashlib.sha256(widget._data)
    retained = {'frame': len(widget._data), 'base': len(widget._base), 'masks': sum(map(len, widget._masks.values()))}
    rng = random.Random(0xACE)
    timings = []
    for occupancy in range(16):
        state = tuple(c if occupancy & (1 << i) else None for i, c in enumerate(colours))
        widget.set_state(state, 2, 0x808080)
        digest.update(widget._data)
    for index in range(240):
        colours = tuple(None if rng.randrange(4) == 0 else rng.randrange(0x1000000) for _ in range(4))
        led = rng.randrange(0x1000000)
        started = perf_counter_ns()
        widget.set_state(colours, index % 4 + 1, led)
        timings.append((perf_counter_ns() - started) / 1e6)
        digest.update(widget._data)
    warm = sample(median_ms=median(timings), retained_bytes=retained, digest=digest.hexdigest())
    trim(0)
    warm_trimmed = sample()
    # A failed layer clears the display. Recovery needs the full immutable
    # source again even when the compact base was already populated.
    last = bytes(widget._data)
    reference = widget._state
    with patch.object(ace_widget, '_inflate', side_effect=ValueError('injected broken ACE layer')):
        assert widget.set_state((None,) * 4, None, 0xFFFFFF)
        assert widget._state is None and widget._data is None
    assert widget.set_state(*reference)
    assert widget._data == last
    widget.destroy()
    return {'start': start, 'cold_staging': cold_samples[0], 'warm': warm, 'warm_trimmed': warm_trimmed}


def scheduler():
    with patch.object(logging.handlers, 'RotatingFileHandler', return_value=logging.StreamHandler()):
        import main

    class AfterPressure(Exception):
        pass

    def stop(_finger):
        raise AfterPressure

    app = main.App.__new__(main.App)
    app.memory_pressure = False
    app.memory_check_at = 0
    app.display_pipeline = NS()
    app.moon = NS(set_touching=stop)
    touch = [False]
    app.touching = lambda: touch[0]
    calls = []
    app.snapshots = NS(shed_snapshots=lambda: calls.append('snapshots'))
    previews = NS(shed_unpinned=lambda: calls.append('previews'))

    def check(now, available, expected):
        with patch.object(main, 'available_kib', return_value=available) as read:
            try:
                app.update_screen(now)
            except AfterPressure:
                pass
        assert app.memory_pressure == expected
        return read.call_count

    with patch.object(main, '_thumb_cache', previews, create=True):
        assert check(1, 66 * 1024, False) == 1
        touch[0] = True
        assert check(2, 65 * 1024, False) == 0
        touch[0] = False
        assert check(2, 65 * 1024, True) == 1
        assert app.capture_idle_snapshot(2) is None
        assert check(2.5, 72 * 1024, True) == 0
        assert check(3, 70 * 1024 - 1, True) == 1
        assert check(4, 70 * 1024, False) == 1
    assert calls == ['previews', 'snapshots', 'previews', 'snapshots']


if __name__ == '__main__':
    app, mode, *arguments = sys.argv[1:]
    sys.path.insert(0, str(Path(app).resolve()))
    if mode == 'snapshots':
        result = snapshots()
    elif mode == 'thumbnails':
        result = thumbnails()
    elif mode == 'scheduler':
        scheduler()
        print('App pressure entry, touch and capture gates passed')
        raise SystemExit
    else:
        result = ace(Path(arguments[0]))
    print(json.dumps(dict(arm=Path(app).name, mode=mode, **result)))
