
#!/usr/bin/env python3
"""Exercise Files paging, Start and active Print in the real LVGL app.

Run under the host LVGL Python environment. APP_DIR can point at a baseline
to collect a paired sample. KOBRA_HOST_SWSCALE points at the host vendor ABI shim.
"""
import argparse
from collections import defaultdict
from colorsys import rgb_to_hsv
from concurrent.futures import ThreadPoolExecutor
import errno
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import tempfile
from threading import Event
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZipFile

from PIL import Image, ImageDraw

from host_app import host_lvgl, stage_app


def fixture(path, index):
    image = Image.new('RGBA', (512, 512), (11, 242, 255, 0))
    draw = ImageDraw.Draw(image)
    color = ((91 + 27 * index) % 256, (159 + 13 * index) % 256, 234)
    draw.polygon([(74, 203), (285, 62), (445, 183), (232, 332)], fill=color)
    draw.polygon([(74, 203), (232, 332), (232, 469), (74, 342)], fill=(36, 54, 83))
    draw.polygon([(232, 332), (445, 183), (445, 310), (232, 469)], fill=(79, 127, 186))
    if index == 0:
        # Near-black PLA with three subtly different surfaces and a soft edge.
        draw.polygon([(74, 203), (285, 62), (445, 183), (232, 332)], fill=(38, 39, 44))
        draw.polygon([(74, 203), (232, 332), (232, 469), (74, 342)], fill=(14, 16, 20))
        draw.polygon([(232, 332), (445, 183), (445, 310), (232, 469)], fill=(24, 26, 32))
        image.save(path)
        return
    for line in range(16):
        offset = line * 6
        draw.line([(96 + offset, 206 + offset), (298 + offset, 78 + offset)],
                  fill=(233, 248, 255, 230), width=2)
    draw.line([(75, 204), (232, 333), (444, 183)], fill=(200, 232, 248, 128), width=3)
    image.save(path)


def summarize(samples):
    def stats(values):
        return [round(x, 3) for x in (statistics.median(values),
                sorted(values)[math.ceil(len(values) * .95) - 1], min(values), max(values))]
    return {stage: stats(values) for stage, values in samples.items() if values}


def check_dark_pixels(pixels):
    source = bytes((16, 16, 16, 255, 33, 33, 33, 255, 0, 255, 0, 0,
                    33, 33, 33, 128, 33, 33, 33, 255, 45, 45, 45, 255))
    result = pixels.convert(source, 6, 1, width=6, height=1, radius=0, band=0)
    shades = result[0::4]
    assert shades[0] < shades[1] == shades[4] == 97 < shades[5]
    assert result[8:12] == b'\x16\x13\x11\xff', 'Interior transparency must reveal the well'
    # Recovering straight RGB after a rounded blend can shift a few levels.
    assert abs(shades[3] - (97 + 22) / 2) <= 3, 'Translucent pixels must retain their coverage'

    for original in ((60, 5, 5), (5, 5, 70), (6, 55, 12), (54, 8, 65)):
        raw = bytes((*original[::-1], 255)) * 4
        lifted = pixels.convert(raw, 2, 2, width=2, height=2, radius=0, band=0)
        rendered = lifted[:3][::-1]
        h, s, _ = rgb_to_hsv(*(channel / 255 for channel in rendered))
        initial_h, initial_s, _ = rgb_to_hsv(*(channel / 255 for channel in original))
        assert min(abs(h - initial_h), 1 - abs(h - initial_h)) < .06, (original, rendered)
        assert s > .75 * initial_s, (original, rendered)
        relative_luma = sum(weight * ((channel / 255 + .055) / 1.055) ** 2.4
                            for weight, channel in zip((.2126, .7152, .0722), rendered))
        assert .115 < relative_luma < .126, (original, rendered)


def check_3mf_fallback(work, moon, thumbs):
    path = work / 'damaged-preview.gcode.3mf'
    large = work / 'preview-0.png'
    small = work / 'preview-0-small.png'
    # Keep a valid IHDR so the corruption is only found during full decode.
    corrupt = large.read_bytes()[:33]

    def pack(large_png, extra_bad=0):
        with ZipFile(path, 'w') as archive:
            archive.writestr('Metadata/slice_info.config', '<config/>')
            archive.writestr('Metadata/plate_1.gcode', '; total layer number: 240')
            archive.writestr('Metadata/plate_1_512x512.png', large_png)
            for index in range(extra_bad):
                archive.writestr(f'Metadata/plate_1_bad{index}.png', corrupt)
            archive.write(small, 'Metadata/plate_1.png')

    pack(corrupt, extra_bad=2)
    exhausted = moon._meta_3mf(path.name, lambda: None)
    assert exhausted['layers'] == 240 and 'thumb' not in exhausted
    pack(corrupt)
    stat = path.stat()
    revision = (path.name, stat.st_mtime_ns, stat.st_size)
    legacy = Path(moon.CACHE) / f'{moon._tag(*revision)}_thumb_plate.png'
    legacy.parent.mkdir(exist_ok=True)
    legacy.write_bytes(corrupt)
    with (patch.object(thumbs, 'available_kib', return_value=0),
          patch.object(shutil, 'copyfileobj') as copy):
        deferred = moon._meta_3mf(path.name, lambda: None)
        copy.assert_not_called()
    assert deferred['layers'] == 240
    assert 'thumb' not in deferred
    client = moon.Moon.__new__(moon.Moon)
    client._meta = {path.name: deferred}
    client._meta_fail = {}
    retry_at = deferred['_preview_retry_at']
    with patch.object(moon.time, 'monotonic', return_value=retry_at - 100):
        assert not client._meta_retry_due(revision)
    with patch.object(moon.time, 'monotonic', return_value=retry_at):
        assert client._meta_retry_due(revision)
    staging = legacy.parent / 'plate-preview.tmp'
    staging.write_bytes(b'previous interrupted copy')
    selected = moon._meta_3mf(path.name, lambda: None)
    assert selected['_revision'] == revision and selected['layers'] == 240
    assert selected['thumb_w'] == selected['thumb_h'] == 288
    cached = Path(selected['thumb'])
    assert cached.read_bytes() == small.read_bytes()
    identity = cached.stat().st_ino
    assert moon._meta_3mf(path.name, lambda: None) == selected
    assert cached.stat().st_ino == identity
    assert not list(cached.parent.glob('*.tmp'))
    staging.write_bytes(b'next interrupted copy')
    client._meta_ready = Event()
    client._want = SimpleNamespace(get_nowait=Mock(side_effect=StopIteration))
    with patch.object(moon, '_lower_worker_priority'):
        try:
            client._meta_loop()
        except StopIteration:
            pass
    assert not staging.exists()

    pack(large.read_bytes())
    fixed = moon._meta_3mf(path.name, lambda: None)
    assert fixed['_revision'] != revision and fixed['thumb'] != selected['thumb']
    assert fixed['thumb_w'] == fixed['thumb_h'] == 512
    assert Path(fixed['thumb']).read_bytes() == large.read_bytes()
    moon._prune_cache({moon._tag(*fixed['_revision'])})
    assert not cached.exists() and not legacy.exists() and Path(fixed['thumb']).exists()
    print('3MF preview fallback, flash-free deferral, retry, stale staging cleanup and cache identity passed')


def check_concurrent_preview_memory(work, moon, thumbs, policy, cache):
    image = work / 'max-preview.png'
    Image.new('RGBA', (1024, 1024), (30, 80, 120, 255)).save(image)
    name = 'concurrent.gcode.3mf'
    with ZipFile(work / name, 'w') as archive:
        archive.writestr('Metadata/slice_info.config', '<config/>')
        archive.write(image, 'Metadata/plate_1.png')

    files_started, plate_queued, release_files = Event(), Event(), Event()
    tint_running, release_tint = Event(), Event()
    held = {'tint': 0, 'png': 0}
    samples, admitted = [], []
    files_workspace = 9728  # Files' 4 MiB source, crop and scratch.
    worker_floor_kib = 49 * 1024 + 512
    initial = policy.TINT_START_KIB + policy.TINT_RESERVE_KIB + files_workspace

    def available():
        return initial - sum(held.values())

    def tint():
        held['tint'] = policy.TINT_RESERVE_KIB
        samples.append(available())
        tint_running.set()
        assert release_tint.wait(5)
        held['tint'] = 0

    decode = cache.decoder.decode_path

    def measured_decode(path, *, admit, **kwargs):
        def reserve(kib):
            if not admit(kib):
                return False
            assert held['png'] == 0
            held['png'] = kib
            admitted.append(kib)
            samples.append(available())
            if path == str(image):
                files_started.set()
                assert release_files.wait(5)
            return True

        try:
            return decode(path, admit=reserve, **kwargs)
        finally:
            if path != str(image):
                held['png'] = 0

    def decode_tile():
        try:
            return cache.files._decode_tile((str(image),), lambda: True, True, name)
        finally:
            held['png'] = 0

    submit = cache._submit

    def notify_submission(*args):
        future = submit(*args)
        if cache._plate_active:
            plate_queued.set()
        return future

    with (patch.object(thumbs, 'available_kib', available),
          patch.object(cache, 'tint_running', tint_running.is_set),
          patch.object(cache.decoder, 'decode_path', measured_decode),
          patch.object(cache, '_submit', notify_submission),
          ThreadPoolExecutor(max_workers=2) as callers):
        try:
            bake = callers.submit(tint)
            assert tint_running.wait(5)
            tile = cache.submit(decode_tile)
            assert files_started.wait(5)
            plate = callers.submit(moon._meta_3mf, name, lambda: None, cache.validate_plate)
            assert plate_queued.wait(5) and cache.decode_active()
            assert admitted == [files_workspace] and not plate.done()
            release_files.set()
            assert tile.result(timeout=5)[0] is not None
            assert plate.result(timeout=5)['thumb_w'] == 1024
            assert admitted == [files_workspace, 4608] and min(samples) >= worker_floor_kib
            # The refused request catches a lowered gate even if admitted samples stay at 52 MiB.
            with patch.object(thumbs, 'available_kib', return_value=policy.TINT_START_KIB + files_workspace - 1):
                try:
                    cache.submit(decode_tile).result(timeout=5)
                except thumbs.FallbackPaused:
                    pass
                else:
                    raise AssertionError('Files admitted a decode into the running tint budget')
        finally:
            release_files.set()
            release_tint.set()
        bake.result(timeout=5)
    print(f'Files, 3MF and tint contention kept {min(samples) / 1024:.0f} MiB available in the host budget model')


def check_disk_parked_warmup(main, cache, metadata):
    hero = SimpleNamespace(cache_sig=None, prepare_tint=Mock(), pressed=False, motion=None, intro_pending=None)
    tints = SimpleNamespace(hero=hero, service=Mock(), ready=lambda: False, disk_parked=True,
                            defer_until=time.monotonic() + 30)
    stat = Path(metadata['thumb']).stat()
    files = [{'path': 'plate.gcode', 'modified_ns': stat.st_mtime_ns, 'size': stat.st_size}]
    home = SimpleNamespace(hero3d=hero, rich_tints=tints)
    app = SimpleNamespace(current=None, screens={main.BROWSE_VIEWS['home']: home},
                          st=lambda: {}, growth_previews=None, growth_pending=True,
                          sorted_files=lambda: files, idle_input_pending=lambda: False,
                          memory_budget=SimpleNamespace(growth_blocked_at=None),
                          moon=SimpleNamespace(prefetch_file_metadata=Mock(), prefetch_settled=lambda _: True,
                                               file_metadata=lambda _: metadata),
                          heap_trim=SimpleNamespace(warmup_done=Mock()), schedule_growth=Mock())
    with (patch.object(cache, 'waiting', {}),
          patch.object(cache, 'prewarm', return_value=True) as prewarm):
        main.App.warm_rich_previews(app)
        prewarm.assert_called_once()
        main.App.warm_rich_previews(app)
    app.heap_trim.warmup_done.assert_called_once()
    app.schedule_growth.assert_called_once()
    assert app.growth_pending
    print('Disk-parked tint allowed preview prewarm and startup heap trim')


def check_read_only_flash(work, cache):
    directory = work / 'read-only-thumbnails'
    directory.mkdir()
    stale = (directory / '.files-write-interrupted', directory / ('a' * 40 + '.xrgb'))
    current = directory / f"v{cache.THUMBNAIL_CACHE_VERSION}-{'b' * 40}.xrgb"
    for path in (*stale, current):
        path.write_bytes(b'\x00' * 4)

    for error in (PermissionError(errno.EACCES, 'permission denied'), OSError(errno.EROFS, 'read-only flash')):
        flash = cache.FlashThumbnails(directory, trace=None)
        with patch.object(cache.os, 'unlink', side_effect=error) as unlink:
            flash._index_disk()
        assert {Path(call.args[0]) for call in unlink.call_args_list} == set(stale)
        assert flash._disk == {current.name: 4}
        assert bytes(flash.load(current.name, 4)) == current.read_bytes()
    print('Flash indexing keeps usable thumbnails when stale bakes cannot be unlinked')


def run(base, output, repeats, prefetch, native_scaler):
    checks_path = Path(__file__).with_name('check-growth-deadline.py')
    spec = importlib.util.spec_from_file_location('growth_checks', checks_path)
    checks = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checks)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kobra-thumb-host-', ignore_cleanup_errors=True) as directory:
        work = Path(directory)
        stage_app(work, base)
        os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                          KOBRA_ADAPTIVE_RAM='1', KOBRA_PRINTMODE='0', KOBRA_UI_BOOST='0',
                          KOBRA_MOONRAKER='http://127.0.0.1:1',
                          KOBRA_THUMB_TRACE=str(output / 'candidate-trace.jsonl'))
        main, moon, lv = host_lvgl(work)
        moon.CACHE = str(work / 'cache')
        import files_thumb_pixels as pixels
        import memory_budget as policy
        import thumb_cache as thumbs
        from ui_priority import Foreground
        from kms_display import Scanout

        if native_scaler:
            pixels.VENDOR_LIB = os.environ['KOBRA_HOST_SWSCALE']
            assert pixels.native_scaler().scale is not None
        else:
            pixels.native_scaler().scale = None
        headroom = 100_000
        policy.available_kib = thumbs.available_kib = lambda: headroom
        policy.rss_kib = lambda: 28 * 1024
        policy.psi_avg10 = lambda: 0
        policy.MemoryBudget.start = lambda *_: None
        Foreground.set_nice = lambda *_: None
        checks.fake_kms(work, (base / 'boot-assets/startup.raw').read_bytes())

        files, meta = [], {}
        for i in range(12):
            name = f'Layer study {i + 1:02}.gcode'
            file = {'path': name, 'size': 124000 + i, 'modified_ns': 100 + i}
            files.append(file)
            big, small = work / f'preview-{i}.png', work / f'preview-{i}-small.png'
            fixture(big, i)
            # Use the same plate render at a lower resolution.
            with Image.open(big) as image:
                image.resize((288, 288), Image.Resampling.LANCZOS).save(small)
            meta[name] = dict(_revision=moon.file_revision(file), time=1750, weight=18,
                              layers=240, swaps=0, tools=[{'t': 0, 'type': 'PLA', 'color': 0x8AB2DC}],
                              thumb=str(big), thumb_w=512, thumb_h=512, thumb_small=str(small),
                              thumb_small_w=288, thumb_small_h=288,
                              thumbnail_variants=[(str(small), 288, 288), (str(big), 512, 512)])

        candidate = hasattr(thumbs, 'PreviewKey')
        if candidate:
            check_read_only_flash(work, thumbs)
            with ZipFile(work / 'plate.gcode.3mf', 'w') as archive:
                archive.writestr('Metadata/slice_info.config', '<config/>')
                archive.writestr('Metadata/plate_1.gcode', '; total layer number: 240')
                archive.writestr('Metadata/plate_2.gcode', '')
                archive.write(work / 'preview-0-small.png', 'Metadata/plate_1.png')
                archive.write(work / 'preview-0.png', 'Metadata/plate_1_512x512.png')
                archive.write(work / 'preview-0.png', 'Metadata/plate_2.png')
            selected = moon._meta_3mf('plate.gcode.3mf', lambda: None)
            assert selected['thumb_w'] == 512 and selected['layers'] == 240
            assert Path(selected['thumb']).read_bytes() == (work / 'preview-0.png').read_bytes()
            check_3mf_fallback(work, moon, thumbs)
            # Alpha-zero RGB is irrelevant. Smaller sources retain their exact footprint.
            red = bytes((20, 30, 180, 255))
            transparent_a = bytes((1, 2, 3, 0))
            transparent_b = bytes((216, 132, 212, 0))
            convert = lambda raw: pixels.convert(raw, 3, 1, width=8, height=4, band=0, radius=0)
            a = convert(transparent_a + red + transparent_a)
            assert a == convert(transparent_b + red + transparent_b) and a.count(red) == 1
            assert thumbs.thumbnail_paths(meta[files[0]['path']])[0].endswith('preview-0.png')
            if hasattr(pixels, 'DARK_GAMMA') or hasattr(pixels, 'WELL_TARGET'):
                dim = bytes((20, 24, 30, 255)) * (128 * 128)
                rendered = pixels.convert(dim, 128, 128, visible=lambda: True)
                offset = ((pixels.HEIGHT - pixels.BAND) // 2 * pixels.WIDTH + pixels.WIDTH // 2) * 4
                if hasattr(pixels, 'WELL_TARGET'):
                    check_dark_pixels(pixels)
                    b, g, r = rendered[offset:offset + 3]
                    assert 94 <= round(.0722 * b + .7152 * g + .2126 * r) <= 99
                else:
                    assert min(rendered[offset:offset + 3]) >= 40
                checkpoints = iter((True, True, False))
                try:
                    pixels.convert(dim, 128, 128, checkpoint=lambda: next(checkpoints))
                except pixels.FallbackPaused:
                    pass
                else:
                    raise AssertionError('Touch did not abort speculative pixel work')

        class FixtureMoon(moon.Moon):
            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.state = self.last_online = checks.READY
                self.files = files
                self.files_ready = True
                self._by_path = {row['path']: row for row in files}
                self._meta = meta.copy()

            def quiet(self, *_args):
                pass

            _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

        def pointer(app):
            device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
            device.set_display(app.disp)
            return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

        main.Moon = FixtureMoon
        main.App.create_pointer = pointer
        app = main.App()
        cache = main._thumb_cache
        check_concurrent_preview_memory(work, moon, thumbs, policy, cache)
        check_disk_parked_warmup(main, cache, meta[files[0]['path']])
        window = app.files_thumbs
        gated = hasattr(window, 'page_drawn')
        if gated and not prefetch:
            window.idle = lambda: False
        original = app.refresh_file_tile
        tiles = {}
        present, publish = {}, {}
        page_seen = None
        samples = defaultdict(list)
        events = []
        prefetch_starts = []
        if gated:
            decode = window._decode_tile

            def observe_decode(sources, wanted_now, foreground, name):
                if not foreground and window.visible_entries() and sources:
                    assert window._presented is not None
                    assert time.monotonic() >= window._prefetch_at
                    prefetch_starts.append(time.monotonic_ns())
                return decode(sources, wanted_now, foreground, name)

            window._decode_tile = observe_decode

        def timed(fn, stage, *, hits_only=False):
            def call(*args, **kwargs):
                start = time.monotonic_ns()
                outcome = fn(*args, **kwargs)
                if outcome is not None or not hits_only:
                    samples[stage].append((time.monotonic_ns() - start) / 1e6)
                return outcome
            return call
        cache.decoder.decode_path = timed(cache.decoder.decode_path, 'png-decode')
        thumbs.convert = timed(thumbs.convert, 'grid-scale')
        thumbs.map_pixels = timed(thumbs.map_pixels, 'map-hit', hits_only=True)
        sample_offsets = [((479 - y) * 800 + 799 - x) * 4
                          for y in (169, 341) for x in (228, 452, 676)]

        def refresh(tile, key, metadata, backing, *args):
            before = time.monotonic_ns()
            changed = original(tile, key, metadata, backing, *args)
            if app.current.key == app.view == ('browse', 'files'):
                tiles[tile] = key, backing is not None
                if gated and key is not None and backing is None and metadata and metadata.get('thumb') and not window.failures.get(key):
                    assert tile.no_image.has_flag(lv.OBJ_FLAG.HIDDEN), 'Loading must show a plain well'
                if backing is not None and key not in publish:
                    done = time.monotonic_ns()
                    publish[key] = done
                    samples['widget-call'].append((done - before) / 1e6)
            return changed
        app.refresh_file_tile = refresh

        complete = Scanout._complete
        def observed_complete(scanout, ns):
            nonlocal page_seen
            frame = scanout._device.pending
            if app.view == ('browse', 'files') and set(present) == {key for key, ready in tiles.values() if ready}:
                shadow = lv.ffi.buffer(scanout._pixels, 800 * 480 * 4)
                if all(frame[i:i + 3] == shadow[i:i + 3] and frame[i:i + 3] != b'\x16\x13\x11'
                       for i in sample_offsets):
                    page_seen = page_seen or ns
            complete(scanout, ns)
        Scanout._complete = observed_complete
        last_tick = time.monotonic()

        def pump(until, timeout=4):
            nonlocal last_tick
            end = time.monotonic() + timeout
            while True:
                now = time.monotonic()
                advance = int((now - last_tick) * 1000)
                lv.tick_inc(advance)
                last_tick += advance / 1000
                lv.timer_handler()
                app.display_pipeline.service()
                app.display_pipeline.present(wait_all=True)
                app.handle_wake()
                if until():
                    return
                if now > end:
                    raise AssertionError((app.view, len(window.ready), tuple(tiles.values()),
                                          (work / 'app.log').read_text()[-6000:]))
                time.sleep(.001)

        def dwell(seconds):
            end = time.monotonic() + seconds
            pump(lambda: time.monotonic() >= end, timeout=seconds + 1)

        def screenshot(name):
            frame = app.display_pipeline.scanout._device.pending
            image = Image.frombytes('RGB', (800, 480), frame, 'raw', 'BGRX')
            image.transpose(Image.Transpose.ROTATE_180).save(output / f'{name}.png')

        def visit(page, mode, action):
            nonlocal page_seen
            tiles.clear()
            publish.clear()
            present.clear()
            page_seen = None
            for item in files[page * 6:page * 6 + 6]:
                present[moon.file_revision(item)] = None
            ready_at_turn = sum(key in window.ready for key in present)
            # This drives the App page action directly. Its timestamp is the
            # logical release, rather than an emulated touch-driver timestamp.
            app.last_touch = time.monotonic()
            start = time.monotonic_ns()
            action()
            pump(lambda: page_seen is not None)
            total_ms = (page_seen - start) / 1e6
            post_ms = (page_seen - max(publish.values())) / 1e6
            samples[mode].append(total_ms)
            samples[f'{mode}-post-publication'].append(post_ms)
            events.append(dict(mode=mode, ready_at_turn=ready_at_turn, page=page, ms=total_ms,
                               post_ms=post_ms, start_ns=start, first_frame_ns=page_seen))

        # Get an active Browse root before measuring. Disable unrelated idle
        # hero work for both arms, while keeping the adaptive Files admission.
        app.prebuild_views.clear()
        app.growth_pending = False
        app.schedule_growth = lambda *_args: None
        app.run_idle_work = lambda *_args: None

        def seed_flash(folder):
            Path(folder).mkdir(exist_ok=True)
            for key, buffer in window.ready.items():
                (Path(folder) / thumbs.files_cache_name(key)).write_bytes(buffer)

        for trial in range(repeats):
            app.nav('home')
            if window._pending is not None:
                pump(lambda: window._pending is None or window._pending.done())
                window.pump()
            window._set_ready({})
            window._attempts.clear()
            folder = str(work / f'raw-{trial}')
            if candidate:
                window.flash.directory = folder
                window.flash._disk = None
            else:
                window.directory = folder
                window._disk = None
            app.files_page = 0
            visit(0, 'cold-first-page', lambda: app.nav('files'))
            if trial == 0:
                screenshot('files')
            dwell(2.30 if gated else .30)
            if gated and not native_scaler:
                next_keys = [moon.file_revision(file) for file in files[6:12]]
                assert not any(key in window.failures for key in next_keys), 'Skipped prefetch was marked failed'
            visit(1, 'forward-after-quiet', lambda: app.files_turn(1))
            seed_flash(folder)
            dwell(.06)
            visit(0, 'return-after-60ms', lambda: app.files_turn(-1))
            # Ensure both arms are measured over raw flash with identical
            # admission flags, even if the baseline skipped flash writes.
            seed_flash(folder)
            window._set_ready({})
            window._attempts.clear()
            visit(1, 'flash-forward', lambda: app.files_turn(1))

        name = files[0]['path']
        start_preview_height = getattr(main, 'PREVIEW_H', 224)
        if candidate and native_scaler:
            pump(lambda: not cache.waiting and cache.pending is None)
            app.last_touch = time.monotonic() - main.IDLE_TOUCH_GAP
            home = app.screens[main.BROWSE_VIEWS['home']]
            ready_tints = SimpleNamespace(hero=SimpleNamespace(cache_sig=None), service=FixtureMoon.quiet,
                                          ready=lambda: True, disk_parked=False)
            with patch.object(home, 'rich_tints', ready_tints, create=True):
                app.warm_rich_previews()
            assert cache.waiting, 'Idle warm-up did not queue a Start preview'
            pump(lambda: not cache.waiting and cache.pending is None)
            warmed = set(cache.entries)

        app.open_start(name)
        if candidate and native_scaler:
            assert not cache.waiting and cache.pending is None, 'Opening warmed Start queued a preview decode'
            assert any(key in warmed and key.width == 256 and key.height == start_preview_height
                       and entry.users > 0 for key, entry in cache.entries.items())
            print('Start used its warmed preview without queuing a decode', flush=True)
        pump(lambda: app.view[1] == 'start' and all(key in cache.entries for key in cache.live.values()))
        dwell(.08)
        screenshot('start')
        if candidate:
            # The timing routes ran in RICH. Let the real print transition enter LEAN.
            app.printmode.enabled = True
        app.moon.state = {**checks.READY,
                           'print_stats': {'state': 'printing', 'filename': name, 'print_duration': 650,
                                           'total_duration': 650, 'info': {'current_layer': 62, 'total_layer': 240}},
                           'virtual_sdcard': {'progress': .27}, 'display_status': {'progress': .27},
                           'mmu': {'action': 'Idle', 'gate': 0, 'gate_status': [1, 0, 0, 0],
                                   'gate_color': ['8AB2DC', '', '', ''], 'gate_material': ['PLA', '', '', '']}}
        app.browse = False
        app.request_update()
        pump(lambda: app.view[0] == 'print' and (not candidate or any(
            key.width == 256 and key.height == 136 and key in cache.entries for key in cache.live.values())))
        dwell(.08)
        screenshot('print')
        if candidate:
            def print_retired_browse():
                return app.view[0] == 'print' and app.printmode.lean and set(app.screens) == {app.view}

            pump(print_retired_browse)
            print_keys = set(cache.entries)
            assert all(key.height == 136 and entry.users > 0 for key, entry in cache.entries.items()), print_keys
            assert print_keys
            assert len(window.ready) <= 6

            app.browse = True
            app.nav('files')
            pump(lambda: app.view[1] == 'files')
            app.open_start(files[1]['path'])
            pump(lambda: app.view[1] == 'start' and any(
                key.height == start_preview_height and entry.users > 0 for key, entry in cache.entries.items()))
            app.browse = False
            app.request_update()
            pump(print_retired_browse)
            assert set(cache.entries) == print_keys and all(entry.users > 0 for entry in cache.entries.values())
            if gated:
                assert bool(prefetch_starts) == prefetch
                if prefetch and native_scaler:
                    assert any(event['mode'] == 'forward-after-quiet' and event['ready_at_turn'] == 6 for event in events)
                for event in events:
                    assert not any(event['start_ns'] <= stamp <= event['first_frame_ns'] for stamp in prefetch_starts)
        log = (work / 'app.log').read_text()
        assert 'Traceback' not in log, log[-10000:]
        rss = int(next(line.split()[1] for line in Path('/proc/self/status').read_text().splitlines()
                       if line.startswith('VmHWM:')))
        result = dict(samples=summarize(samples), count=repeats, routes=events, peak_rss_kib=rss)
        (output / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps({key: value for key, value in result.items() if key != 'routes'}))
        app.display_pipeline.close()
        if cache.worker is not None:
            cache.worker.shutdown(wait=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--repeats', type=int, default=24)
    parser.add_argument('--no-prefetch', action='store_true')
    parser.add_argument('--no-native-scaler', action='store_true')
    args = parser.parse_args()
    run(args.app.resolve(), args.output.resolve(), args.repeats, not args.no_prefetch, not args.no_native_scaler)
