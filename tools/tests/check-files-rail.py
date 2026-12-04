#!/usr/bin/env python3
"""Replay B72's six-thumbnail burst and 490 ms Home/Files rail taps on host LVGL."""

import argparse
import logging
import os
from pathlib import Path
import resource
import runpy
import subprocess
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import patch

from host_app import host_lvgl, stage_app


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURE = runpy.run_path(str(HERE / 'check-growth-deadline.py'))


def build_artifacts(work, lvgl):
    artifacts = work / 'artifacts'
    artifacts.unlink()
    artifacts.mkdir()
    native = ROOT / 'native'
    flags = ['cc', '-O3', '-shared', '-fPIC']
    subprocess.run([*flags, native / 'ui_transition/ui_transition_rows.c',
                    '-o', artifacts / 'ui_transition.so'], check=True)
    (work / 'libhero_display.so').unlink()
    subprocess.run([*flags, native / 'hero_display/hero_display.c', '-o', work / 'libhero_display.so'], check=True)
    lv_flags = [*flags, '-DLV_CONF_INCLUDE_SIMPLE', '-I', lvgl / 'lvgl', '-I', lvgl / 'build']
    (work / 'fx_snapshot.so').unlink()
    subprocess.run([*lv_flags, native / 'fx_snapshot/snapshot.c', '-o', work / 'fx_snapshot.so'], check=True)
    subprocess.run([*lv_flags, native / 'snapshot_repair/snapshot_repair.c',
                    '-o', artifacts / 'snapshot_repair.so'], check=True)


def replay(work, base, lvgl):
    stage_app(work, base)
    build_artifacts(work, lvgl)
    os.environ.update(KOBRA_PRINTMODE='0', KOBRA_ADAPTIVE_RAM='0', KOBRA_LVGL_STOCK='1',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='1', KOBRA_TRANSITION='slide',
                      KOBRA_TAB='home', KOBRA_CACHE=str(work / 'cache'),
                      KOBRA_MOONRAKER='http://127.0.0.1:1')
    main, moon, lv = host_lvgl(work)
    import files_thumb_pixels as thumbs
    import kms_display as kms
    from ui_transition import PERIOD_NS

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = dict(FIXTURE['READY'])
            self.files = [{'path': f'Plate {i}.gcode', 'modified': i} for i in range(6)]
            self.files_ready = True

        def quiet(self, *_args, **_kwargs):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

    class Log(logging.Handler):
        def emit(self, record):
            if record.msg == 'rail nav tab=%s effect=%s reason=%s render_ms=%.2f':
                decisions.append(record.args[:3])

    def allocate_snapshot(scanout):
        fb, handle, pitch, mapping = scanout._device.create_buffer()
        fd = os.open(os.devnull, os.O_RDONLY)
        page = kms.Page(fb, handle, pitch, lv.ffi.from_buffer('uint8_t[]', mapping))
        snapshot = kms.Snapshot(page, fd, mapping)
        scanout._snapshots.append(snapshot)
        return snapshot

    def queue_flip(device, _fb_id):
        # Real DRM queues an ID. The growth fixture also copies the complete
        # frame for its boot checks, which would charge each extra slide slot.
        device.flip_deadline = time.monotonic() + .5

    decisions = []
    main.log.addHandler(Log())
    main.Moon = FixtureMoon
    main.Foreground.set_nice = lambda *_: None
    main.App.create_pointer = lambda app: SimpleNamespace(
        indev=lv.evdev_create(lv.INDEV_TYPE.POINTER, None), reports=SimpleNamespace(queue=[]),
        monotonic_reports=True)
    FIXTURE['fake_kms'](work, bytes(kms.SIZE))
    kms.Display.close_handle = lambda *_: None
    kms.Display.queue = queue_flip
    kms.Scanout.allocate_snapshot = allocate_snapshot
    kms.Snapshot.sync = lambda *_args, **_kwargs: None
    app = main.App()
    app.files_thumbs.pump = lambda *_args, **_kwargs: None
    scanout = app.display_pipeline.scanout
    home, files = (main.BROWSE_VIEWS[name] for name in ('home', 'files'))
    reference = lv.ffi.new('uint8_t[]', kms.SIZE)
    ui_cpu = 0

    def settle():
        for _ in range(12):
            app.display_pipeline.service()
            scanout.wait_idle()
            if app.snapshots is None or app.snapshots.transition is None:
                break
        else:
            raise AssertionError('rail slide did not finish')

    def refresh():
        lv._lvgl.lv_refr_now(lv.ffi.NULL)
        scanout.wait_idle()

    def pixels(page):
        return lv.ffi.buffer(page.pixels, kms.SIZE)[:]

    def rgb_equal(a, b):
        # The fourth byte of XRGB8888 is padding.
        return all(a[channel::4] == b[channel::4] for channel in range(3))

    def tap(target):
        nonlocal ui_cpu
        started = time.thread_time_ns()
        app.last_touch = time.monotonic()
        app.nav(target[1], rail=True)
        app.render()
        assert app.view == target, (target, app.view)
        animated = app.snapshots.transition is not None
        settle()
        if not animated:
            refresh()
        ui_cpu += time.thread_time_ns() - started
        rail.renderer.render(app.scr, app.display_pipeline.snapshot_scratch, reference)
        assert rgb_equal(pixels(scanout._front), lv.ffi.buffer(reference, kms.SIZE)[:]), decisions[-1]

    # Warm the same two endpoints that B72 had already cached before the burst.
    app.nav('files')
    refresh()
    app.nav('home')
    refresh()
    app.first_frame_rendered = True
    for _ in range(12):
        app.capture_idle_snapshot(time.monotonic())
        if app.snapshots is not None and all(key in app.snapshots.entries for key in (files, home)):
            break
    rail = app.snapshots
    assert rail is not None and rail.neon is not None and rail.repair_enabled, (work / 'app.log').read_text()
    assert all(rail.entries[key].screen is app.screens[key] for key in (files, home))
    assert not any(tile.preview_pixels for tile in app.screens[files].files_tiles)

    # No general idle capture can run during this recorded burst. Keep the
    # 490 ms inter-tap interval, with publication during the first Files visit.
    first_tap = time.monotonic()
    for step in range(12):
        time.sleep(max(0, first_tap + step * .49 - time.monotonic()))
        tap(files if step % 2 == 0 else home)
        if step == 0:
            keys = [moon.file_revision(record) for record in app.moon.files]
            images = {key: bytes((18 + i * 32, 95, 142, 255)) * (thumbs.WIDTH * thumbs.HEIGHT)
                      for i, key in enumerate(keys)}
            started = time.thread_time_ns()
            app.files_thumbs._set_ready(images)
            app.render()
            assert all(tile.preview_pixels is not None for tile in app.current.files_tiles)
            lv._lvgl.lv_refr_now(lv.ffi.NULL)
            entry = rail.entries[files]
            assert entry.damage.blocked == 'damage-pixel-limit'
            assert scanout.busy and entry.dirty
            scanout.wait_idle()
            ui_cpu += time.thread_time_ns() - started
            saved_pixels = pixels(scanout._front)
        elif step % 2 == 0:
            assert rgb_equal(pixels(scanout._front), saved_pixels), decisions[-1]

    cuts = [row for row in decisions if row[1] != 'slide']
    files_cuts = sum(row[0] == 'files' for row in cuts)
    print(f'{files_cuts}/6 Files cuts, {len(decisions) - len(cuts)}/12 slides, '
          f'{ui_cpu / 1e6:.1f} ms measured UI CPU, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss} KiB peak RSS, '
          '12 pixel-identical endpoints', flush=True)
    assert len(decisions) == 12 and not cuts, cuts

    tap(files)
    app.files_thumbs._set_ready(dict(zip(keys, reversed(tuple(images.values())))))
    app.render()
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    app.current.root.invalidate()
    scanout.wait_idle()
    assert entry.dirty, 'a newer invalidation must disqualify the queued frame'
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    app.printmode.shed_pending = True
    scanout.wait_idle()
    assert entry.dirty, 'a pending LEAN shed must disqualify the queued frame'
    app.printmode.shed_pending = False
    app.current.root.invalidate()
    refresh()
    assert not entry.dirty, 'the next confirmed Files frame should renew the snapshot'
    rail.renderer.render(app.scr, app.display_pipeline.snapshot_scratch, reference)
    assert rgb_equal(pixels(entry.page), lv.ffi.buffer(reference, kms.SIZE)[:])

    app.files_thumbs._set_ready(images)
    app.render()
    lv._lvgl.lv_refr_now(lv.ffi.NULL)
    assert scanout.busy and entry.damage.files_frame is not None
    with patch.object(app.current, 'files_drag_x', 1):
        assert not rail.stage_files_capture(app.current, scanout, scanout._pending, app.snapshot_stamp)
    assert entry.damage.files_frame is None, 'a rejected stage must clear the previous receipt'
    assert rail.stage_files_capture(app.current, scanout, scanout._pending, app.snapshot_stamp)
    # The kernel has a new touch report one vblank later. The app observes
    # the flip before reading evdev, so touching() alone cannot see this tap.
    lv.tick_inc(round(PERIOD_NS / 1e6))
    read_fd, write_fd = os.pipe()
    app.pointer.fd = read_fd
    try:
        os.write(write_fd, b'\x01')
        with patch.object(rail, 'write_snapshot', wraps=rail.write_snapshot) as write_snapshot:
            scanout.wait_idle()
            write_snapshot.assert_not_called()
        assert entry.dirty and entry.damage.files_frame is None

        app.current.root.invalidate()
        lv._lvgl.lv_refr_now(lv.ffi.NULL)
        assert scanout.busy and entry.damage.files_frame is not None
        # Replay a next flip waiting behind this receipt in the fake KMS queue.
        prepared = scanout._prepared = scanout._front
        with (patch.object(main, 'select_fds', side_effect=OSError('input state unavailable')) as poll,
              patch.object(rail, 'write_snapshot', wraps=rail.write_snapshot) as write_snapshot):
            scanout.collect_flip()
            poll.assert_called_once_with([read_fd], [], [], 0)
            write_snapshot.assert_not_called()
        assert scanout._pending is prepared and scanout._prepared is None
        assert entry.dirty and entry.damage.files_frame is None
        scanout.wait_idle()
    finally:
        del app.pointer.fd
        os.close(read_fd)
        os.close(write_fd)
    tap(home)
    app.prebuild_views.clear()  # The replay deliberately warms only Home and Files.
    with patch.object(app, '_state', app.st()):
        for _ in rail.keys:
            app.run_idle_work(app.idle_work_deadline(), capture=True)
            if not entry.dirty:
                break
    assert not entry.dirty, 'idle capture must refresh the snapshot after the tap'
    tap(files)
    assert decisions[-1][1] == 'slide', decisions[-1]

    app.moon.light = not app.moon.light
    app.files_thumbs._set_ready({**images, keys[0]: images[keys[1]]})
    app.render()
    refresh()
    assert not entry.dirty, 'a single tile publication also renews the snapshot'
    assert entry.stamp == app.snapshot_stamp(app.current), 'capture must use the current light stamp'
    tap(home)
    tap(files)
    assert decisions[-1][1] == 'slide', decisions[-1]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=ROOT / 'app')
    parser.add_argument('--lvgl', type=Path,
                        default=Path(os.environ['KOBRA_HOST_LVGL']).resolve().parent)
    args = parser.parse_args()
    # A real minute boundary can change the clock while the six returns run.
    wall = time.time()
    with TemporaryDirectory(prefix='files-rail-') as directory, patch.object(time, 'time', lambda: wall):
        replay(Path(directory), args.app.resolve(), args.lvgl.resolve())
