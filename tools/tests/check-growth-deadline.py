#!/usr/bin/env python3
"""Regression test for the adaptive growth deadline, using host LVGL and in-process fixtures.

Before the fix, an infinite browse prebuild deadline reached the LVGL growth timer and raised OverflowError
during the boot bridge or a guarded Error-view update. The test drives the real App with a fake Moonraker, a
fake KMS device and a scripted MemAvailable:

  bridge        boot bridge view: growth waits, then starts and drains after Home activates
  error         Error view in PrintMode, including a NaN deadline: growth waits for browse activation
  adaptive-off  KOBRA_ADAPTIVE_RAM=0: no growth timer, prebuild drains on its own
  all           run the three cases, each in a fresh process

Each run also checks hard memory pressure and recovery still gate growth, and that app.log has no traceback.

It needs a host (x86-64) build of the printer's LVGL with the stock Python binding, built from the same LVGL
commit and lv_conf.h as the printer. Point KOBRA_HOST_LVGL at the directory that contains the importable `lvgl`
package.

usage: KOBRA_HOST_LVGL=/path/to/pylv python3 -B tools/tests/check-growth-deadline.py [APP_DIR] CASE
"""

import argparse
import math
import mmap
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

CASES = ('bridge', 'error', 'adaptive-off')
READY = {
    'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
    'print_stats': {'state': 'standby'},
    'heaters': {'available_heaters': ['extruder', 'heater_bed']},
    'extruder': {'temperature': 24, 'target': 0}, 'heater_bed': {'temperature': 21, 'target': 0},
    'mmu': {'action': 'Idle'},
}
ERROR = {**READY, 'print_stats': {'state': 'error', 'message': 'fixture prior job failed'}}


def stage_app(work, base):
    """Link the app into a private directory, with main.py logging into it."""
    for item in base.iterdir():
        if item.name != 'main.py':
            (work / item.name).symlink_to(item)
    text = (base / 'main.py').read_text()
    (work / 'main.py').write_text(text.replace("'/tmp/kobra-ui.log'", repr(str(work / 'app.log'))))


def host_lvgl(work):
    """Import main.py against host LVGL with a memory framebuffer and a no-op pointer."""
    os.environ.setdefault('KOBRA_DIM_AFTER', '900')
    sys.path.insert(0, os.environ['KOBRA_HOST_LVGL'])
    sys.path.insert(1, str(work))
    import lvgl as lv

    ffi, lib = lv.ffi, lv._lvgl
    framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, _area, _pixels):
        lib.lv_display_flush_ready(display)

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(_indev, data):
        data.point.x = data.point.y = 0
        data.state = 0

    def fbdev():
        display = lv.display_create(800, 480)
        lib.lv_display_set_color_format(display._pointer, 0x11)   # XRGB8888, as on the printer
        display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
        display.set_flush_cb(flush)
        return display

    def evdev(_kind, _path):
        indev = lv.indev_create()
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_read_cb(read)
        return indev

    lv.linux_fbdev_create = fbdev
    lv.linux_fbdev_set_file = lambda *_: None
    lv.display.set_rotation = lambda *_: None
    lv.evdev_create = evdev
    lv.evdev_grab_device = lambda *_: None
    lv.evdev_set_calibration = lambda *_: None
    host_lvgl.keep = (framebuffer, flush, read)

    import moon
    import main
    main.HERE = moon.GCODES = str(work)
    main.App.reset_touch_axes = staticmethod(lambda: None)
    main.App.backlight = lambda *_: None
    main.App.reboot = lambda *_args, **_kwargs: None
    main.App.to_stock = lambda *_args, **_kwargs: None
    main.App.keep_stock_paused = lambda *_: None
    return main, moon, lv


def fake_kms(work, physical_boot):
    """Use the real DisplayPipeline and Scanout with fixtures for libdrm and /dev/fb0."""
    import fbdev_180
    import kms_display

    sysfs = work / 'fb-sysfs'
    sysfs.mkdir()
    for key, value in {'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'}.items():
        (sysfs / key).write_text(value)
    device_path = work / 'fb0'
    device_path.write_bytes(physical_boot)
    fbdev_180.Path = lambda _name: sysfs
    fbdev_180.open = lambda _device, *args, **kwargs: device_path.open(*args, **kwargs)
    kms_display.available_kib = lambda: 100_000
    kms_display.cma_released_kib = lambda: 0
    pages = {}

    scanned = []

    class Device:
        def __init__(self):
            stage = os.environ.get('KOBRA_BOOT_STAGE')
            if stage:
                assert Path(stage).read_text() == 'handoff\n', 'app took KMS before acquiring boot ownership'
            assert device_path.read_bytes() == physical_boot, 'fb0 changed before KMS initialized'
            self.fd = os.open(os.devnull, os.O_RDONLY)
            self.library = SimpleNamespace(drmModeRmFB=lambda _fd, _id: 0)

        def create_buffer(self):
            key = len(pages) + 1
            pages[key] = mmap.mmap(-1, len(physical_boot))
            return key, key, 3200, pages[key]

        def remember_console(self):
            assert len(pages) == 2
            assert device_path.read_bytes() == physical_boot, 'fb0 changed during KMS page allocation'

        def queue(self, fb_id):
            if not scanned:
                assert device_path.read_bytes() == physical_boot, 'fb0 changed before the first KMS flip'
            self.flip_deadline = time.monotonic() + .5
            self.pending = pages[fb_id][:]

        def wait(self):
            stamp = time.monotonic_ns()
            scanned.append(stamp)
            return stamp

        def restore(self):
            pass

    kms_display.Display = Device


def run(base, case, work):
    stage_app(work, base)
    for key in tuple(os.environ):
        if key.startswith('KOBRA_') and key != 'KOBRA_HOST_LVGL':
            del os.environ[key]
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1',
                      KOBRA_ADAPTIVE_RAM='0' if case == 'adaptive-off' else '1')
    if case != 'error':
        os.environ['KOBRA_PRINTMODE'] = '0'
    main, moon, lv = host_lvgl(work)
    main.ICONS = str(work / 'assets/lucide-sub.ttf')

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            if case != 'bridge':
                self.state = self.last_online = ERROR if case == 'error' else READY

        def quiet(self, *_args):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = quiet

    def pointer(app):
        device = lv.evdev_create(lv.INDEV_TYPE.POINTER, None)
        device.set_display(app.disp)
        return SimpleNamespace(indev=device, reports=SimpleNamespace(queue=[]))

    main.Moon = FixtureMoon
    main.App.create_pointer = pointer
    assets = base / 'boot-assets'
    fake_kms(work, (assets / 'startup.raw').read_bytes())
    if case == 'bridge':
        stage, receipt = work / 'stage', work / 'handoff'
        stage.write_text('loading\n')
        header, first_frame, *_ = (assets / 'hero.index').read_text().splitlines()
        receipt.write_text(f'v1 0 {time.monotonic_ns()} {header.split()[-1]} {first_frame}\n')
        os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))

    import memory_budget as policy
    from ui_priority import Foreground

    headroom = 64 * 1024
    policy.available_kib = lambda: headroom
    policy.rss_kib = lambda: 30 * 1024
    policy.psi_avg10 = lambda: 0
    Foreground.set_nice = lambda *_: None
    # Drive the real sampler synchronously for deterministic pressure and recovery.
    policy.MemoryBudget.start = lambda *_: None

    callbacks = []
    service_growth = main.App.service_growth

    def record_growth(app, timer):
        callbacks.append(time.monotonic())
        service_growth(app, timer)

    main.App.service_growth = record_growth
    app = main.App()
    home = main.BROWSE_VIEWS['home']
    last_tick = time.monotonic()

    def pump(seconds, until=lambda: False):
        nonlocal last_tick
        end = time.monotonic() + seconds
        while True:
            now = time.monotonic()
            ms = int((now - last_tick) * 1000)
            lv.tick_inc(ms)
            last_tick += ms / 1000
            lv.timer_handler()
            app.display_pipeline.service()
            app.display_pipeline.present(wait_all=True)
            app.handle_wake()
            if until() or now >= end:
                return
            time.sleep(.005)

    if case == 'adaptive-off':
        assert app.view == home and app.memory_budget is None
        assert math.isfinite(app.prebuild_at) and app.prebuild_views
        assert not app.growth_pending and not hasattr(app, 'growth_timer')
        pump(8, until=lambda: not app.prebuild_views)
        assert not app.prebuild_views and not callbacks
        assert set(main.BROWSE_TABS) <= app.screens.keys()
        return

    if case == 'bridge':
        assert app.view == main.BOOT_VIEW and not app.printmode.enabled
    else:
        assert app.view == main.VIEWS['error'] and app.printmode.enabled
        assert app.printmode.lean and app.files_cache_lean and not app.growth_pending
        app.tick()
        app.printmode.idle_since = time.monotonic() - 11
        app.update_due(app.update_timer)
        assert app.view == main.VIEWS['error'] and not app.printmode.lean

    assert math.isinf(app.prebuild_at) and app.prebuild_views and app.growth_pending
    assert not app.files_cache_lean and not app.printmode.lean_requested()
    if case == 'error':
        app.prebuild_at = float('nan')
        app.schedule_growth()
    pump(.1)
    assert not callbacks and app.growth_pending

    app.moon.state = app.moon.last_online = READY
    app.render()
    # Isolate browse activation as the source of the growth timer wakeup.
    app.update_timer.pause()
    assert app.view == home and math.isfinite(app.prebuild_at)
    assert app.prebuild_views and app.growth_pending
    pump(.1)
    assert not callbacks
    pump(10, until=lambda: not app.growth_pending)
    assert callbacks and not app.prebuild_views, (len(callbacks), app.prebuild_views)
    assert not app.growth_pending and app.growth_files_ready
    assert set(main.BROWSE_TABS) <= app.screens.keys()
    app.update_timer.resume()

    # Hard pressure closes speculative admission. Recovering on Home rearms it.
    headroom = 39 * 1024
    app.memory_budget.sample(time.monotonic())
    app.handle_wake(main.MEMORY_CHANGED)
    assert app.memory_budget.level == 2 and app.files_cache_lean
    assert not app.growth_pending and not app.memory_budget.can_grow()
    headroom = 64 * 1024
    app.memory_budget.sample(app.memory_budget.sample_at)
    app.handle_wake(main.MEMORY_CHANGED)
    assert app.memory_budget.level == 0 and not app.files_cache_lean
    assert app.growth_pending and app.memory_budget.can_grow()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('app', type=Path, nargs='?', default=Path(__file__).resolve().parents[2] / 'app',
                        help='app directory (default: the repo app/)')
    parser.add_argument('case', choices=CASES + ('all',))
    args = parser.parse_args()
    if not os.environ.get('KOBRA_HOST_LVGL'):
        parser.error('set KOBRA_HOST_LVGL to the directory containing the host LVGL `lvgl` package')
    if args.case == 'all':
        failed = [case for case in CASES
                  if subprocess.run([sys.executable, '-B', __file__, str(args.app), case]).returncode]
        sys.exit(f'FAIL {" ".join(failed)}' if failed else 0)
    with tempfile.TemporaryDirectory(prefix='growth-deadline-test-') as temporary:
        work = Path(temporary)
        run(args.app.resolve(), args.case, work)
        log = (work / 'app.log').read_text()
        assert 'Traceback (most recent call last)' not in log, log
    print(f'PASS {args.case}')


if __name__ == '__main__':
    main()
