"""Guarded KMS runner with a paint-only burst hook for the dynamic nice comparison."""
import csv
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_app import FAKE_URL, install_guards


def run():
    if os.environ['KOBRA_MOONRAKER'] != FAKE_URL:
        raise SystemExit('expected fake Moonraker')
    runtime = Path(os.environ['KOBRA_APP_PID_PATH']).parent
    output = Path(os.environ['KOBRA_BENCH_RUN'])
    install_guards(runtime, output.parent)
    sys.path.insert(0, str(Path.cwd()))
    host = os.environ.get('PRINT_LIVE_HOST_CHECK') == '1'
    if host:
        sys.path.insert(0, '/home/z/design-host/pylv')
    import main
    import moon
    from kms_display import Scanout
    from ui_priority import Foreground
    if host:
        from nice_host_display import use_headless_display
        use_headless_display(main)

    gcodes = output / 'gcodes'
    gcodes.mkdir()
    moon.GCODES = str(gcodes)
    moon.CACHE = str(output / 'cache')
    lv = main.lv
    frames, flushes, switches, bursts = [], [], [], []
    focus = [None]
    original_button = main.button
    original_moon = main.Moon
    original_set = Foreground.set_nice
    moon_workers = {}

    def task_ids():
        return {str(thread.native_id): thread.name for thread in threading.enumerate()}

    def make_moon(*args, **kwargs):
        before = task_ids()
        client = original_moon(*args, **kwargs)
        moon_workers.update({tid: name for tid, name in task_ids().items() if tid not in before})
        return client

    def button(parent, x, y, w, h, label, *args, **kwargs):
        obj = original_button(parent, x, y, w, h, label, *args, **kwargs)
        if label == 'Tune' and (x, y) == (442, 390):
            focus[0] = obj
        return obj

    def set_nice(foreground, level):
        if not host:
            original_set(foreground, level)
        switches.append({'t': time.monotonic(), 'nice': level,
                         'tids': {str(tid): os.getpriority(os.PRIO_PROCESS, tid) for tid in foreground.tasks}})

    def blocked(*args, **kwargs):
        raise RuntimeError('printer restart refused during the benchmark')

    main.Moon, main.button, Foreground.set_nice = make_moon, button, set_nice
    cls = main.App
    cls.reboot = cls.to_stock = blocked
    cls.keep_stock_paused = cls.backlight = cls.reset_touch_axes = lambda *args: None
    (runtime / 'app.pid').write_text(str(os.getpid()))
    signal.signal(signal.SIGTERM, main.stop_requested)
    app = cls()
    capture = {'start': None, 'render': False, 'until': 0.0, 'flush_base': 0}
    submitted, rendered, completed = {}, set(), set()
    ready = False

    def is_print():
        return app.view == main.VIEWS['print'] and app.current is app.screens.get(app.view) and not app.modal_open()

    def mark_ready(frame):
        nonlocal ready
        if not ready and frame in rendered and frame in completed and is_print():
            (output / 'workers.json').write_text(json.dumps(moon_workers))
            (output / 'ready.json').write_text(json.dumps({'print_frame': frame, 'headless': host}))
            (output / 'app.ready').touch()
            ready = True

    original_submit, original_complete = Scanout._submit, Scanout._complete

    def submit(scanout, page):
        if not ready and capture['render'] and is_print():
            submitted[page.fb_id] = capture['start']
        return original_submit(scanout, page)

    def complete(scanout):
        page = scanout._pending
        result = original_complete(scanout)
        if not ready and page is not None and scanout._front is page:
            frame = submitted.pop(page.fb_id, None)
            if frame is not None:
                completed.add(frame)
                mark_ready(frame)
        return result

    Scanout._submit, Scanout._complete = submit, complete

    def refresh_start(_):
        capture['start'], capture['render'] = time.monotonic(), False
        capture['flush_base'] = len(flushes)

    def render_start(_):
        capture['render'] = True

    def refresh_ready(_):
        now, start = time.monotonic(), capture['start']
        if capture['render'] and start is not None:
            frames.append({'start': start, 'end': now, 'ms': (now - start) * 1000,
                           'burst': start < capture['until'], 'boosted': app.ui_priority.started is not None})
            if not ready and is_print() and len(flushes) > capture['flush_base']:
                rendered.add(start)
                if host:
                    completed.add(start)  # The headless flush completes synchronously.
                mark_ready(start)
        capture['render'] = False

    def flush(event):
        area = lv.ffi.cast('lv_area_t *', event.get_param())
        if area != lv.ffi.NULL:
            flushes.append((time.monotonic(), area.x1, area.y1, area.x2, area.y2))

    def burst(_):
        if app.view != main.VIEWS['print'] or focus[0] is None or app.modal_open():
            raise RuntimeError('paint-only hook requires the unobstructed Print screen')
        if app.display_pipeline is None or app.display_pipeline.mode != 'KMS page flip':
            raise RuntimeError('paint-only hook requires KMS scanout')
        button = focus[0]
        event = SimpleNamespace(get_current_target_obj=lambda: button)
        started = time.monotonic()
        bursts.append(started)
        capture['until'] = started + 1.20
        step = 0

        def paint(timer):
            nonlocal step
            if step % 2 == 0:
                app.ui_priority.interaction()
                main.show_press(button)
            else:
                app.ui_priority.extend()
                main._tap_up(event)
            step += 1
            if step == 6:
                timer.delete()

        lv.timer_create(paint, 80, None).ready()

    def dump(*args):
        with (output / 'flush.csv').open('w') as stream:
            csv.writer(stream).writerows(flushes)
        (output / 'frames.json').write_text(json.dumps(frames))
        (output / 'boosts.json').write_text(json.dumps(switches))
        (output / 'bursts.json').write_text(json.dumps(bursts))
        (output / 'dump.ready').touch()

    for name, callback in (('REFR_START', refresh_start), ('RENDER_START', render_start),
                           ('REFR_READY', refresh_ready), ('FLUSH_START', flush)):
        main.widget_event(app.disp, callback, getattr(lv.EVENT_CODE, name))
    lv.timer_create(main.safe(burst), 1400 if host else 10000, None)
    if is_print():
        app.scr.invalidate()
    main.MOTION.request_frame()
    signal.signal(signal.SIGUSR1, dump)
    try:
        app.run()
    finally:
        dump()


if __name__ == '__main__':
    run()
