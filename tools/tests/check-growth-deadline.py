#!/usr/bin/env python3
"""Regression test for the adaptive growth deadline, using host LVGL and in-process fixtures.

Before the fix, an infinite browse prebuild deadline reached the LVGL growth timer and raised OverflowError
during the boot bridge or a guarded Error-view update. The test drives the real App with a fake Moonraker, a
fake KMS device and a scripted MemAvailable:

  bridge        boot bridge view: growth waits, then starts and drains after Home activates
  error         Error view in PrintMode, including a NaN deadline: growth waits for browse activation
  adaptive-off  KOBRA_ADAPTIVE_RAM=0: no growth timer, prebuild drains on its own
  shed-failure  a broken cache leaves the UI, later sheds and glyph recovery working
  away-from-home  finish tint and cache growth after leaving Home before idle confirmation
  all           run each case in a fresh process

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

from host_app import host_lvgl, stage_app

CASES = ('bridge', 'error', 'adaptive-off', 'shed-failure', 'away-from-home')
READY = {
    'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
    'print_stats': {'state': 'standby'},
    'heaters': {'available_heaters': ['extruder', 'heater_bed']},
    'extruder': {'temperature': 24, 'target': 0}, 'heater_bed': {'temperature': 21, 'target': 0},
    'mmu': {'action': 'Idle'},
}
ERROR = {**READY, 'print_stats': {'state': 'error', 'message': 'fixture prior job failed'}}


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
    codec = os.environ.get('KOBRA_HERO_CODEC_LIB') or base.parent / 'native/hero_codec/build/libhero_codec.so'
    stage_app(work, base)
    for key in tuple(os.environ):
        if key.startswith('KOBRA_') and key != 'KOBRA_HOST_LVGL':
            del os.environ[key]
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1',
                      KOBRA_ADAPTIVE_RAM='0' if case == 'adaptive-off' else '1')
    if case not in ('error', 'away-from-home'):
        os.environ['KOBRA_PRINTMODE'] = '0'
    if case == 'away-from-home':
        os.environ['KOBRA_HERO_TINT_WORKER'] = '1'
    main, moon, lv = host_lvgl(work)
    if case == 'shed-failure':
        import hero_codec

        if hero_codec.library() is None:
            raise SystemExit(f'shed-failure needs a loadable host hero codec: {codec}')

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
    fbdev = lv.linux_fbdev_create

    def display():
        # Install after lv.init(), as the printer's fbdev driver does. A manual
        # tick in pump() would charge render time to timers already armed by render().
        lv.tick_set_cb(lambda: (time.monotonic_ns() // 1_000_000) & 0xffffffff)
        return fbdev()

    lv.linux_fbdev_create = display
    app = main.App()
    home = main.BROWSE_VIEWS['home']

    def pump(seconds, until=lambda: False):
        end = time.monotonic() + seconds
        while True:
            lv.timer_handler()
            app.display_pipeline.service()
            app.display_pipeline.present(wait_all=True)
            app.handle_wake()
            if until() or time.monotonic() >= end:
                return
            time.sleep(.005)

    if case == 'away-from-home':
        import rich_tints

        # No loaded colours in READY. Supply an executable for the readiness
        # gate so this exercises asynchronous pack preparation without a child.
        rich_tints.WORKER = Path('/bin/true')
        hero = app.active_home_hero()
        assert hero is not None and hero.ok
        assert app.printmode.lean and app.printmode.idle_since is not None
        app.nav('settings')
        assert app.view == main.BROWSE_VIEWS['settings'] and app.printmode.lean
        app.printmode.idle_since -= 11
        app.tick()
        assert not app.printmode.lean
        pump(7, until=lambda: not app.growth_pending)
        settled = len(callbacks)
        pump(1)
        count = len(callbacks)
        print(f'away from Home: callbacks={count}, after settling={count - settled}, '
              f'pending={app.growth_pending}, identity ready={bool(hero.assets.identity)}', flush=True)
        assert hero.assets.identity and not app.growth_pending and app.growth_files_ready
        assert 0 < settled <= 16 and count == settled, (settled, count)
        assert app.view == main.BROWSE_VIEWS['settings']
        return

    if case == 'shed-failure':
        from thumb_cache import FILES_PAGE_SIZE, PIXEL_BYTES, files_cache_name
        from unittest.mock import patch

        budget = app.memory_budget
        calls = []

        def failing_shed(_level):
            raise RuntimeError('injected shed failure')

        budget.register_cache('healthy fixture', order=30, cost_kib=lambda: 1,
                              shed=lambda level: calls.append((level, app.glyph_warmup.shed_for_pressure)))
        budget.register_cache('broken fixture', order=1, cost_kib=lambda: 1, shed=failing_shed)
        del app.pointer.reports
        assert not app.memory_trim_busy()
        app.pointer.reports = SimpleNamespace(queue=[])
        pump(.05)

        hero = app.active_home_hero()
        assert hero is not None and hero.ok and hero.shown is not None, (
            f'shed-failure needs an animated hero on Home (active view: {app.view!r})\n'
            f'{(work / "app.log").read_text()}')
        shown = hero.shown

        def warm_hero():
            key = hero._frame_key()
            neighbour = ((key[0] + 1) % hero.assets.count, *key[1:])
            frames = hero.frames
            frames.request(key, key, (neighbour,), lambda _: False)
            deadline = time.monotonic() + 3
            while not frames.cache_bytes and time.monotonic() < deadline:
                time.sleep(.005)
            assert budget.cache_costs_kib()['hero frames'] > 0

        warm_hero()
        files = app.files_thumbs
        app.moon.files = [{'path': f'bench-{index}.gcode', 'modified': index, 'size': 128}
                          for index in range(FILES_PAGE_SIZE + 1)]
        keys = [moon.file_revision(record) for record in app.moon.files]
        app.moon.file_metadata = lambda _key: {}
        for file_key in keys:
            files.flash.store(files_cache_name(file_key), b'\x30' * PIXEL_BYTES)
        app.tab = 'files'
        app.render()

        def warm_files():
            pump(3, until=lambda: all(file_key in files.ready for file_key in keys))
            assert set(files.ready) == set(keys)

        def plant_surface():
            image = lv.image(app.scr)
            app.surfaces.copies[image] = 4096
            main.widget_event(image, lambda _: app.surfaces.copies.pop(image, None), lv.EVENT_CODE.DELETE)
            assert budget.cache_costs_kib()['surface copies'] >= 16
            return image

        warm_files()
        surface = plant_surface()
        headroom = 43 * 1024
        budget.sample(time.monotonic())
        app.handle_wake(main.MEMORY_CHANGED)
        assert app.memory_pressure and budget.level == policy.SOFT_SHED
        assert calls == [(policy.SOFT_SHED, True)]
        assert app.glyph_warmup.shed_for_pressure and app.glyph_warmup.jobs is None
        assert app.heap_trim.shed_requested
        assert hero.frames.cache_bytes == 0 and hero.shown is shown
        assert surface not in app.surfaces.copies
        assert set(files.ready) == set(keys[:-1])
        assert app.view == main.BROWSE_VIEWS['files']
        headroom = 64 * 1024
        budget.sample(budget.sample_at)
        app.handle_wake(main.MEMORY_CHANGED)
        assert not app.memory_pressure and not app.glyph_warmup.shed_for_pressure
        assert app.glyph_warmup.jobs is not None
        warm_files()
        app.tab = 'home'
        app.render()
        warm_hero()
        plant_surface()

        app.printmode.active = True
        with patch.object(main._thumb_cache, 'shed_unpinned', wraps=main._thumb_cache.shed_unpinned) as previews:
            app.display_pipeline.present(wait_all=True)
            assert app.service_memory_budget(False) is True
            assert app.service_memory_budget(False) is True
            previews.assert_called_once()
        assert app.surfaces.copies  # LEAN without pressure keeps surface motion copies.
        return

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
    deadline = app.prebuild_at
    pump(10, until=lambda: not app.growth_pending)
    assert callbacks and not app.prebuild_views, (len(callbacks), app.prebuild_views)
    assert callbacks[0] >= deadline - .001, (callbacks[0], deadline)  # LVGL ticks in whole milliseconds.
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
        expected = 1 if args.case == 'shed-failure' else 0
        assert log.count('Traceback (most recent call last)') == expected, log
        if expected:
            assert 'RuntimeError: injected shed failure' in log, log
    print(f'PASS {args.case}')


if __name__ == '__main__':
    main()
