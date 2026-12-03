"""Record completed fbdev refreshes for timed gestures against the fake Moonraker."""
import argparse
import fcntl
import gzip
import json
import logging.handlers
import os
from pathlib import Path
import resource
import sys
import threading
import time

from swipe import contact, frame

ROOT = Path(__file__).resolve().parent


def require_grab(_device):
    # The binding's wrapper returns void even when the evdev grab fails.
    handles = []
    for path in Path('/proc/self/fd').iterdir():
        try:
            if os.readlink(path) == '/dev/input/event0':
                handles.append(int(path.name))
        except FileNotFoundError:
            continue
    if len(handles) != 1:
        raise RuntimeError(f'Expected one LVGL evdev descriptor, found {handles}')
    fcntl.ioctl(handles[0], 0x40044590, 1)  # EVIOCGRAB, ARM int


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('variant', choices=('baseline', 'candidate'))
    parser.add_argument('scenario')
    parser.add_argument('--fast', action='store_true', help='8 ms input and 16 ms refresh, with precise LVGL ticks')
    parser.add_argument('--capture', action='store_true', help='sample framebuffer separately from timing runs')
    args = parser.parse_args()
    if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
        parser.error('the panel probe requires the fake Moonraker')
    lock = Path('/tmp/panel.lock/owner')
    owner = os.environ['MOTION_OWNER']
    if not owner.startswith('review-motion ') or lock.read_text().strip() != owner:
        parser.error('the panel lock is not owned by this review-motion session')
    evidence = Path(os.environ['MOTION_EVIDENCE_DIR'])
    if Path('/useremain/tmp/review-motion').resolve() not in evidence.resolve().parents:
        parser.error('motion traces must be written to the track on flash')
    os.chdir(ROOT / args.variant)
    sys.path.insert(0, str(ROOT / args.variant))
    rot = logging.handlers.RotatingFileHandler
    logging.handlers.RotatingFileHandler = lambda _path, **kw: rot(evidence / 'probe-ui.log', **kw)
    import main as ui
    import moon
    logging.handlers.RotatingFileHandler = rot
    if ui.Moon is not moon.Moon or moon.BASE != 'http://127.0.0.1:7199':
        parser.error('the UI did not use the fake Moonraker')
    lv = ui.lv
    lv.evdev_grab_device = require_grab
    scenario = json.loads((ROOT / (args.scenario + '.json')).read_text())
    ui.DEMO = scenario.get('demo')
    if 'dim_after' in scenario:
        ui.DIM_AFTER = scenario['dim_after']

    events = []
    start = time.monotonic_ns()

    def record(name, *fields):
        events.append(((time.monotonic_ns() - start) / 1e6, name, *fields))

    import gc
    gc_t0 = [0]

    def gc_cb(phase, info):
        if phase == 'start':
            gc_t0[0] = time.monotonic_ns()
        else:
            ms = (time.monotonic_ns() - gc_t0[0]) / 1e6
            if ms >= 5:
                record('gc', info.get('generation'), round(ms, 1), info.get('collected'))
    gc.callbacks.append(gc_cb)

    # Record which callbacks the app actually runs on a tap (clicks, overlay/tune, render queue).
    for name in ('tune', 'open_overlay', 'files_turn', 'open_start', 'nav', 'dismiss_toast', 'toggle_light'):
        if hasattr(ui.App, name):
            orig = getattr(ui.App, name)

            def wrap(self, *a, _orig=orig, _name=name, **k):
                record('call', _name, [repr(x)[:40] for x in a])
                return _orig(self, *a, **k)
            setattr(ui.App, name, wrap)

    if hasattr(ui, 'Motion'):
        original_start = ui.Motion.start
        sequence = 0

        def animation_start(motion, owner, update, spec, done=None, after_paint=False):
            nonlocal sequence
            sequence += 1
            ident = sequence
            caller = sys._getframe(1)
            name = caller.f_code.co_name
            while name in ('translate', 'enter_cue'):
                caller = caller.f_back
                name = caller.f_code.co_name
            record('animation', ident, name, spec[0], caller.f_lineno)

            def draw(t):
                changed = update(t)
                if changed:
                    record('animation-change', ident)
                return changed

            def finish():
                if done is not None:
                    done()
                record('animation-end', ident)

            return original_start(motion, owner, draw, spec, done=finish, after_paint=after_paint)

        ui.Motion.start = animation_start

    class ProbeApp(ui.App):
        # Stock UI remains paused. Reboot and handback are blocked even if a test hits Settings.
        def keep_stock_paused(self):
            pass

        def to_stock(self, force=False):
            raise RuntimeError('unavailable in the panel probe')

        reboot = to_stock

        def render(self):
            before = self.scr
            t0 = time.monotonic_ns()
            pressed = self.touch.get_state() == lv.INDEV_STATE.PRESSED.value
            super().render()
            if self.scr is not before:
                record('render', (time.monotonic_ns() - t0) / 1e6, self.view, pressed)

        def act(self, kind, **kw):
            record('action', kind)
            super().act(kind, **kw)

    app = ProbeApp()
    shared = None
    if args.scenario == 'ab':
        from perfmon import Monitor
        shared = Monitor(lv, evidence / 'perf.csv')
        shared.attach(app.disp)
    if args.fast:
        app.disp.get_refr_timer().set_period(16)
        app.touch.get_read_timer().set_period(8)
    refresh = [0]
    pixels = [0]
    refresh_start = [0]
    touch_point = lv.point()
    start = time.monotonic_ns()
    initial_cpu = time.process_time()

    def begin(_):
        refresh_start[0] = time.monotonic_ns()
        pixels[0] = 0

    def flush(e):
        refresh[0] += 1
        area = lv.ffi.cast('lv_area_t *', e.get_param())
        if area != lv.ffi.NULL:
            pixels[0] += (area.x2 - area.x1 + 1) * (area.y2 - area.y1 + 1)

    def ready(_):
        if refresh[0]:
            duration_ms = (time.monotonic_ns() - refresh_start[0]) / 1e6
            record('refresh', refresh[0], duration_ms, pixels[0])
            refresh[0] = 0

    app.disp.add_event_cb(begin, lv.EVENT_CODE.REFR_START, None)
    app.disp.add_event_cb(flush, lv.EVENT_CODE.FLUSH_START, None)
    app.disp.add_event_cb(ready, lv.EVENT_CODE.REFR_READY, None)
    def input_event(code):
        app.touch.get_point(touch_point)
        p = touch_point._pointer[0]
        record('indev', code, p.x, p.y)

    for code in ('PRESSED', 'RELEASED', 'PRESS_LOST'):
        app.touch.add_event_cb(lambda _, code=code: input_event(code), getattr(lv.EVENT_CODE, code), None)

    work = []
    touches = []
    for action in scenario['events']:
        t, label, cmd, *params = action
        if cmd == 'touch':
            x, y, hold, *target = params
            for dt, *packet in contact(x, y, *(target or (x, y)), hold):
                touches.append((t + dt, label, packet))
        elif cmd != 'shot' or args.capture:
            work.append((t, label, cmd, params))
    stop_touch = threading.Event()

    def inject():
        if lock.read_text().strip() != owner:
            return
        with open('/dev/input/event0', 'wb', buffering=0) as device:
            down = False
            try:
                for t, label, params in touches:
                    if stop_touch.wait(max(0, (start + round(t * 1e9) - time.monotonic_ns()) / 1e9)):
                        break
                    if params[2] is not None:
                        down = params[2]
                        record('inject', label, down)
                    frame(device, *params)
            finally:
                if down and lock.read_text().strip() == owner:
                    frame(device, down=False, tracking_id=-1)

    touches.sort()
    injector = threading.Thread(target=inject)
    injector.start()
    work.sort()
    last = start
    next_memory_check = start
    minimum_memory = None
    old_view = None
    for t, label, cmd, params in work + [(scenario['end'], 'end', 'end', [])]:
        deadline = start + round(t * 1e9)
        while True:
            now = time.monotonic_ns()
            if now >= deadline:
                break
            if now >= next_memory_check:
                available = next(int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines()
                                 if line.startswith('MemAvailable:'))
                if available < 60 * 1024:
                    print(f'MemAvailable {available} KiB fell below 60 MiB', file=sys.stderr, flush=True)
                    stop_touch.set()
                    injector.join()
                    raise SystemExit(1)
                minimum_memory = available if minimum_memory is None else min(minimum_memory, available)
                next_memory_check = now + 1_000_000_000
            elapsed = (now - last) // 1_000_000
            lv.tick_inc(elapsed)
            last = last + elapsed * 1_000_000 if args.fast else now
            h0 = time.monotonic_ns()
            nxt = lv.timer_handler()
            h_ms = (time.monotonic_ns() - h0) / 1e6
            if h_ms >= 40:
                record('handler', round(h_ms, 1))
            view = (app.view, app.files_page, bool(app.overlay), app.finger, app.dimmed,
                    bool(app.toast_obj), app.ctl_tab)
            if view != old_view:
                record('state', *view)
                old_view = view
            interval = min(.05, max(.001 if args.fast else .01, int(nxt) / 1000))
            s0 = time.monotonic_ns()
            time.sleep(interval)
            over = (time.monotonic_ns() - s0) / 1e6 - interval * 1000
            if over >= 20:
                record('oversleep', round(over, 1))
        if cmd == 'progress':
            ui.DEMO = None
            fake_status = dict(scenario['status'])
            fake_status['virtual_sdcard'] = {'progress': params[0]}
            (ROOT / 'fake.json.new').write_text(json.dumps({'status': fake_status}))
            (ROOT / 'fake.json.new').replace(ROOT / 'fake.json')
            record(cmd, label, params[0])
        elif cmd == 'notice':
            app.moon.notice = (params[0], params[1], time.monotonic())
            record(cmd, label)
        elif cmd == 'shot':
            with open('/dev/fb0', 'rb', buffering=0) as fb:
                # Keep panel RAM bounded during longer screenshot sequences.
                with gzip.open(evidence / (label + '.bgra.gz'), 'wb', compresslevel=1) as shot:
                    shot.write(fb.read(800 * 480 * 4))
        elif cmd == 'grid':
            # Lower-bound cost of moving the six visible, fully populated tiles.
            if app.view == ('browse', 'files') and args.variant == 'candidate':
                grid = app.scr.get_child(app.scr.get_child_count() - 1)
                ui.MOTION.translate(grid, 'x', 0, 128, ui.TAB_IN)
                record(cmd, label)
        elif cmd == 'mark':
            record(cmd, label)
    injector.join()
    if shared is not None:
        try:
            shared.write()
            if shared.file is not None:
                shared.file.close()
        except Exception as error:  # perf.csv is secondary evidence; never lose probe.json
            print('perfmon write failed:', error, file=sys.stderr)
    events.sort()
    out = dict(variant=args.variant, scenario=args.scenario, events=events, fast=args.fast,
               start_monotonic=start / 1e9,
               files=len(app.moon.files), cpu_ms=round((time.process_time() - initial_cpu) * 1000, 2),
               min_available_kib=minimum_memory, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               post_log=(ROOT / 'fake-posts.log').read_text()
               if (ROOT / 'fake-posts.log').exists() else '')
    (evidence / 'probe.json').write_text(json.dumps(out))


if __name__ == '__main__':
    main()
