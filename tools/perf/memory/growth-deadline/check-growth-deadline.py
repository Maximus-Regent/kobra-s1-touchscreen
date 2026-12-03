#!/usr/bin/env python3
"""Exercise the growth deadline using host LVGL and in-process printer fixtures."""

import argparse
import math
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
from types import SimpleNamespace


SCRATCH = Path(__file__).resolve().parents[3]
INTEG = SCRATCH / 'integ'
READY = {
    'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
    'print_stats': {'state': 'standby'},
    'heaters': {'available_heaters': ['extruder', 'heater_bed']},
    'extruder': {'temperature': 24, 'target': 0}, 'heater_bed': {'temperature': 21, 'target': 0},
    'mmu': {'action': 'Idle'},
}
ERROR = {**READY, 'print_stats': {'state': 'error', 'message': 'fixture prior job failed'}}


def run(base, case, work):
    boot = runpy.run_path(str(INTEG / 'evidence/art-r41-l178/boot/check-boot-art.py'))
    boot['setup'](work, base)
    for key in tuple(os.environ):
        if key.startswith('KOBRA_'):
            del os.environ[key]
    os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1',
                      KOBRA_ADAPTIVE_RAM='0' if case == 'adaptive-off' else '1')
    if case != 'error':
        os.environ['KOBRA_PRINTMODE'] = '0'

    sys.argv[:] = ['sim.py', os.devnull, str(work), str(work)]
    sim = SCRATCH / 'design/host/sim.py'
    host = {}
    exec(compile(sim.read_text().split('\napp = M.App()\n', 1)[0], str(sim), 'exec'), host)
    main, moon, lv = (host[key] for key in ('M', 'moon', 'lv'))
    main.HERE = moon.GCODES = str(work)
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
    boot['fake_kms'](work, (assets / 'startup.raw').read_bytes())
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path, help='patched app directory')
    parser.add_argument('case', choices=('bridge', 'error', 'adaptive-off'))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='growth-deadline-test-') as temporary:
        work = Path(temporary)
        run(args.app.resolve(), args.case, work)
        log = (work / 'app.log').read_text()
        assert 'Traceback (most recent call last)' not in log, log
    print(f'PASS {args.case}')
