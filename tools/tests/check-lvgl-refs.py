#!/usr/bin/env python3
"""Check retained LVGL references and RSS after real host touchscreen navigation.

Run with KOBRA_HOST_LVGL pointing at the host build's stock Python binding.
Pass an optional app directory to exercise the same workload on a baseline.
"""
import argparse
from collections import Counter
import gc
import os
from pathlib import Path
from runpy import run_path
import sys
import tempfile
import time

from host_app import host_lvgl, stage_app


TURNS = 200
WARMUP = 20
RSS_TOLERANCE_KIB = 512


class Clock:
    ms = 100_000

    def monotonic(self):
        return self.ms / 1000

    def monotonic_ns(self):
        return self.ms * 1_000_000

    def __getattr__(self, name):
        return getattr(time, name)


def run(base, work):
    ready = run_path(str(Path(__file__).with_name('check-growth-deadline.py')))['READY']
    stage_app(work, base)
    os.environ.pop('KOBRA_DEMO', None)
    os.environ.update(KOBRA_PRINTMODE='0', KOBRA_ADAPTIVE_RAM='0', KOBRA_LVGL_STOCK='1',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0', KOBRA_TAB='files',
                      KOBRA_CACHE=str(work / 'cache'), KOBRA_MOONRAKER='http://127.0.0.1:1',
                      KOBRA_DIM_AFTER='900')
    sys.path.insert(0, os.environ['KOBRA_HOST_LVGL'])
    import lvgl as lv

    rotate = lv.display.set_rotation
    ui, moon, lv = host_lvgl(work)
    lv.display.set_rotation = rotate
    from memory_budget import rss_kib
    from queued_pointer import QueuedPointer
    import ui_motion

    printing = {**ready, 'print_stats': {'state': 'printing', 'filename': 'Part 00.gcode'}}

    class FixtureMoon(moon.Moon):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.state = self.last_online = ready
            self.files = [{'path': f'Part {i:02}.gcode', 'modified': i} for i in range(12)]
            self.files_ready = True

        def quiet(self, *_args, **_kwargs):
            pass

        _subscribe = _initial_status = _refresh_loop = _job_loop = _meta_loop = send = quiet

    clock = ui.time = ui_motion.time = Clock()
    ui.Moon = FixtureMoon
    ui.Foreground.set_nice = lambda *_: None
    ui.App.create_display_pipeline = lambda *_: None
    read_fd, write_fd = os.pipe()
    ui.App.create_pointer = lambda app: QueuedPointer(
        lv, app.disp, 800, 480, app.wake_on_press, path=f'/proc/self/fd/{read_fd}', grab=False)
    errors = []
    original_hook = sys.unraisablehook
    sys.unraisablehook = lambda error: errors.append(error.exc_value)
    try:
        app = ui.App()
        exercise(ui, lv, app, clock, write_fd, rss_kib, printing)
        assert app.pointer.error is None, app.pointer.error
        assert not errors, errors
        assert 'Traceback' not in (work / 'app.log').read_text()
    finally:
        sys.unraisablehook = original_hook
        os.close(write_fd)
        os.close(read_fd)
        if 'app' in locals():
            app.pointer.close()


def exercise(ui, lv, app, clock, write_fd, rss_kib, printing):
    from queued_pointer import INPUT_EVENT

    def pump(frames=18):
        for _ in range(frames):
            clock.ms += 16
            lv.tick_inc(16)
            lv.timer_handler()

    def report(x, y, down, *, edge=False):
        events = [(3, 0x35, 800 - x), (3, 0x36, 480 - y)]
        if edge:
            events.append((3, 0x39, 1 if down else -1))
        events.append((0, 0, 0))
        seconds, ms = divmod(clock.ms, 1000)
        raw = b''.join(INPUT_EVENT.pack(seconds, ms * 1000, *event) for event in events)
        assert os.write(write_fd, raw) == len(raw)
        app.read_touch()
        pump(1)

    def tap(x, y):
        report(x, y, True, edge=True)
        report(x, y, False, edge=True)
        pump()

    def page_turn(i, drag):
        target = 1 - app.files_page
        if drag:
            start, end = (640, 320) if target else (240, 560)
            step = (end - start) // 8
            report(start, 196, True, edge=True)
            for x in range(start + step, end + step, step):
                report(x, 196, True)
            report(end, 196, False, edge=True)
            pump()
        else:
            tap(752 if target else 680, 96)
        assert app.files_page == target and app.current.files_drag_x == 0, (i, drag, app.files_page)
        assert not app.modal_open(), (i, drag)

    def rail(i):
        tab, y = (('home', 44), ('controls', 284), ('filament', 124),
                  ('settings', 436), ('files', 204))[i % 5]
        tap(52, y)
        assert app.view == ui.BROWSE_VIEWS[tab], app.view

    def print_cycle(_):
        app.back_to_print()
        pump()
        assert app.view == ui.VIEWS['print'], app.view
        app.browse = True
        app.nav('files')
        pump()
        assert app.view == ui.BROWSE_VIEWS['files'], app.view

    def tune(_):
        app.tune()
        pump()
        assert app.overlay is not None
        app.close_overlay()
        pump()
        assert app.overlay is None

    def dialog(_):
        now = clock.monotonic()
        app.moon.notice = 'Fixture command error. Check the print.', True, now
        app.toast_tick(now, None)
        pump()
        assert app.toast_obj is not None
        app.dismiss_toast()
        pump()
        assert app.toast_obj is None

    def sample():
        gc.collect()
        refs = Counter(type(obj).__name__ for obj in lv._objects.values())
        return refs, rss_kib()

    failures = []

    def soak(name, operation):
        # Prime the views, glyphs and page previews before measuring steady state.
        for i in range(WARMUP):
            operation(i)
        before, start_rss = sample()
        peak_rss = start_rss
        growth = Counter()
        for i in range(TURNS):
            operation(i)
            if (i + 1) % WARMUP == 0:
                after, rss = sample()
                peak_rss = max(peak_rss, rss)
                growth |= after - before
        print(f'{name}: {sum(before.values())} -> {sum(after.values())} references, '
              f'growth {dict(growth)}, RSS {start_rss} -> {rss} KiB (peak {peak_rss} KiB)')
        if growth or peak_rss - start_rss > RSS_TOLERANCE_KIB:
            failures.append(name)

    pump()
    assert app.view == ui.BROWSE_VIEWS['files'], app.view
    soak('arrows', lambda i: page_turn(i, False))
    soak('drags', lambda i: page_turn(i, True))
    soak('mixed', lambda i: page_turn(i, i % 4 in (1, 2)))
    soak('rail', rail)
    app.moon.state = app.moon.last_online = printing
    soak('Print', print_cycle)
    app.back_to_print()
    pump()
    soak('Tune', tune)
    soak('dialogs', dialog)
    assert not failures, f'LVGL reference or RSS growth in {", ".join(failures)}'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path, nargs='?', default=Path(__file__).resolve().parents[2] / 'app')
    args = parser.parse_args()
    if not os.environ.get('KOBRA_HOST_LVGL'):
        parser.error('set KOBRA_HOST_LVGL to the directory containing the host lvgl package')
    with tempfile.TemporaryDirectory(prefix='kobra-lvgl-refs-') as tmp:
        run(args.app.resolve(), Path(tmp))
