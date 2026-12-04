#!/usr/bin/env python3
"""Archived reproducer for the pre-fix app. Run tools/tests/check-growth-deadline.py on current builds."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import time
from types import SimpleNamespace

INTEG = Path(__file__).resolve().parents[1]
fixture = runpy.run_path(str(INTEG / 'evidence/art-r41-l178/boot/check-boot-art.py'))
base = Path(sys.argv[1]).resolve()
case = sys.argv[2] if len(sys.argv) > 2 else 'bridge'
assert case in ('bridge', 'warm', 'ready', 'error')

with tempfile.TemporaryDirectory(prefix='growth-deadline-') as temporary:
    work = Path(temporary)
    fixture['setup'](work, base)
    for key in ('KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_SPLASH_SHOWN'):
        os.environ.pop(key, None)
    os.environ.update(KOBRA_HERO_TINT_WORKER='0', KOBRA_CACHE=str(work / 'cache'),
                      KOBRA_MOONRAKER='http://127.0.0.1:7199')
    sys.argv[:] = ['sim.py', '/dev/null', str(work), str(work)]
    sim = INTEG.parent / 'design/host/sim.py'
    host = {}
    exec(compile(sim.read_text().split('\napp = M.App()\n', 1)[0], str(sim), 'exec'), host)
    main, moon, lv = (host[key] for key in ('M', 'moon', 'lv'))
    main.HERE = str(work)
    main.ICONS = str(work / 'assets/lucide-sub.ttf')

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            if case == 'ready':
                self.state = self.last_online = fixture['READY']
            elif case == 'error':
                self.state = self.last_online = {
                    'online': True, 'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
                    'print_stats': {'state': 'error', 'message': 'fixture prior job failed'},
                    'heaters': {'available_heaters': ['extruder', 'heater_bed']},
                    'extruder': {'temperature': 24, 'target': 0}, 'heater_bed': {'temperature': 21, 'target': 0},
                    'mmu': {'action': 'Idle'},
                }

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
    fixture['fake_kms'](work, (assets / 'startup.raw').read_bytes())
    if case in ('bridge', 'ready'):
        stage, receipt = work / 'stage', work / 'handoff'
        stage.write_text('loading\n')
        header, *frames = (assets / 'hero.index').read_text().splitlines()
        pack_id = header.split()[-1]
        receipt.write_text(f'v1 0 {time.monotonic_ns()} {pack_id} {frames[0]}\n')
        os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))

    schedule_growth = main.App.schedule_growth

    def trace_deadline(app, delay=0):
        print(f'view={app.view!r} prebuild_at={app.prebuild_at!r} '
              f'prebuild_views={len(app.prebuild_views)} growth_pending={app.growth_pending} '
              f'lean_requested={app.printmode.lean_requested()}', flush=True)
        return schedule_growth(app, delay)

    main.App.schedule_growth = trace_deadline
    app = main.App()
    print(f'App initialized: {app.view!r}', flush=True)
    if case == 'error':
        app.keep_stock_paused = lambda: None
        assert app.printmode.enabled and app.printmode.lean and app.printmode.idle_since is not None
        assert app.view == main.VIEWS['error']
        app.tick()
        app.printmode.idle_since = time.monotonic() - 11
        print('Aged standby confirmation by 11 seconds; PrintMode remains enabled', flush=True)
        app.tick()
