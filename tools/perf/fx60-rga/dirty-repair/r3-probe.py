"""Optional host-only profiling and controlled timer-stall injection."""
import cProfile
import os
import pstats
import time


def instrument_app(ui):
    if os.environ.get('FX_REPAIR_NO_PRESS') == '1':
        ui.App.service_rail_press = lambda _app: None

    if os.environ.get('FX_REPAIR_PROFILE') == '1':
        profiles = {tab: cProfile.Profile() for tab in ('settings', 'filament')}
        counts = {tab: [] for tab in profiles}
        prepare = ui.App.prepare_snapshot
        profiled_run = ui.App.run

        def profiled(app, screen, *args, **kwargs):
            if app.rail_target == screen.key and screen.key[1] in profiles:
                tab = screen.key[1]
                started = time.thread_time()
                try:
                    return profiles[tab].runcall(prepare, app, screen, *args, **kwargs)
                finally:
                    counts[tab].append(round((time.thread_time() - started) * 1000, 3))
            return prepare(app, screen, *args, **kwargs)

        def finish(app):
            try:
                return profiled_run(app)
            finally:
                for tab, profile in profiles.items():
                    if profile.getstats():
                        print(f'Release projection profile for {tab}, UI thread ms {counts[tab]}')
                        pstats.Stats(profile).strip_dirs().sort_stats('cumulative').print_stats(20)

        ui.App.prepare_snapshot, ui.App.run = profiled, finish

    if os.environ.get('FX_REPAIR_STALL') == '1':
        stalled_run = ui.App.run
        timer = ui.lv.timer_handler
        latest = None

        def stalled(app):
            def handler():
                nonlocal latest
                rail = getattr(app, 'snapshots', None)
                if rail is not None and rail.effect == 'slide' and rail.pipelined_active:
                    producer = rail.transition
                    if producer is not latest:
                        latest = producer
                        time.sleep(.020)
                return timer()

            ui.lv.timer_handler = handler
            try:
                return stalled_run(app)
            finally:
                ui.lv.timer_handler = timer

        ui.App.run = stalled


def drag_probe(replay, evdev, report_touch, wait_for):
    if os.environ.get('FX_REPAIR_DRAG') != '1':
        return
    app = replay.app
    wait_for(lambda: app.view == ('browse', 'home') and app.snapshots is not None
             and app.rail_cache_ready() and all(entry.screen is not None for entry in app.snapshots.entries.values()),
             'warmed pages for drag probe', timeout=45)
    target = app.screens[('browse', 'filament')]
    wait_for(lambda: target.cache.get('tb_n') != f"{round(app.moon.state['extruder']['temperature'])}°",
             'stale destination temperature before drag')
    hits = app.snapshots.hits
    report_touch(evdev, 52, 124, True, 899)
    try:
        wait_for(lambda: app.rail_press is not None and 'result' in app.rail_press[4],
                 'speculative rail projection during held contact', timeout=3)
        report_touch(evdev, 320, 124, True, 899)
        wait_for(lambda: app.rail_press is None, 'drag discards the press preparation', timeout=2)
    finally:
        report_touch(evdev, 320, 124, False, 0)
    wait_for(lambda: app.contact is None, 'drag release', timeout=2)
    assert app.view == ('browse', 'home') and app.snapshots.hits == hits and app.rail_target is None
    print('PASS: drag off a speculatively prepared rail button left Home active and queued no slide', flush=True)
    time.sleep(2.2)
