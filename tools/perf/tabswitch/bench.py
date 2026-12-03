#!/usr/bin/env python3
"""Measure real LVGL rail taps against a local fixture under WSL.

Run with /home/z/venv-design/bin/python -B bench.py APP OUT [--profile].
Display/evdev substitutes follow scratch/integ/panel-l8-dry-app.py.
"""
import argparse
import cProfile
from contextlib import chdir
import json
import logging.handlers
import multiprocessing as mp
import os
from pathlib import Path
import pstats
import queue
import shutil
import statistics
import sys
import threading
import time
from types import SimpleNamespace

from PIL import Image, ImageChops


SCRATCH = Path(__file__).resolve().parents[2]
HOST = Path('/home/z/design-host')
FIXTURE = (SCRATCH / 'integ/evidence/panel-design-idle-ab-l172/stage.kWiOCf').resolve()
W, H = 800, 480
STRIDE, SIZE = W * 4, W * H * 4
TABS = dict(home=(52, 44), filament=(52, 124), files=(52, 204),
            controls=(52, 284), settings=(52, 432))
NOW = time.perf_counter_ns


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('app', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--trials', type=int, default=24)
    parser.add_argument('--gap', type=float, default=.16, help='seconds after each presented frame')
    parser.add_argument('--warm', type=float, default=12)
    parser.add_argument('--idle', type=float, default=0)
    parser.add_argument('--adaptive', choices=('0', '1'), default='1')
    parser.add_argument('--no-snapshots', action='store_true')
    parser.add_argument('--cold', action='store_true')
    parser.add_argument('--profile', action='store_true')
    parser.add_argument('--memory', action='store_true')
    parser.add_argument('--verify-pixels', action='store_true')
    parser.add_argument('--freshness', action='store_true', help='change hidden Settings telemetry before a cut')
    return parser.parse_args()


def rss_kib():
    with open('/proc/self/smaps_rollup') as proc:
        return next(int(line.split()[1]) for line in proc if line.startswith('Rss:'))


class Bench:
    def __init__(self, lv, ui, out, args):
        self.lv, self.ui = lv, ui
        self.ffi, self.native = lv.ffi, lv._lvgl
        self.out = out
        self.profile_enabled = args.profile
        self.verify_pixels = args.verify_pixels
        self.measure_memory = args.memory
        self.profiles = {}
        self.shadow = self.ffi.new('uint8_t[]', SIZE)
        self.buffer = self.ffi.new('uint8_t[]', SIZE)
        self.scratch = self.ffi.new('uint8_t[]', SIZE)
        self.frames = queue.Queue()
        self.sample = None
        self.armed = None
        self.app = None
        self.front = None
        self.started = NOW()
        self.allocations = {tab: [] for tab in TABS}
        self.memory_events = []

    def display(self):
        lv, ffi, native = self.lv, self.ffi, self.native
        fmt = lv.COLOR_FORMAT.XRGB8888.value
        rotation = lv.DISPLAY_ROTATION._180.value

        @ffi.callback('uint32_t(void)')
        def clock():
            return (NOW() - self.started) // 1_000_000

        @ffi.callback('void(lv_display_t*, lv_area_t*, uint8_t*)')
        def flush(display, area, pixels):
            start = NOW()
            a = area[0]
            offset = ((H - 1 - a.y2) * W + W - 1 - a.x2) * 4
            stride = native.lv_display_get_buf_active(display).header.stride
            native.lv_draw_sw_rotate(pixels, self.shadow + offset, a.x2 - a.x1 + 1,
                                     a.y2 - a.y1 + 1, stride, STRIDE, rotation, fmt)
            native.lv_display_flush_ready(display)
            if self.active_destination() and 'end' not in self.sample:
                self.sample['flush'] += NOW() - start
            if native.lv_display_flush_is_last(display):
                self.front = None
                self.publish('lvgl')

        native.lv_tick_set_cb(clock)
        display = lv.display_create(W, H)
        display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
        display.set_buffers(self.buffer, None, SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)
        display.set_flush_cb(flush)
        self.callbacks = clock, flush
        self.ui.widget_event(display, self.render_started, lv.EVENT_CODE.RENDER_START)
        self.ui.widget_event(display, self.render_ready, lv.EVENT_CODE.RENDER_READY)
        self.ui.widget_event(display, self.refresh_started, lv.EVENT_CODE.REFR_START)
        return display

    def pipeline(self, _):
        bench = self

        class Scanout:
            busy = False

            def allocate_snapshot(self):
                return SimpleNamespace(pixels=bench.ffi.new('uint8_t[]', SIZE), sync=lambda **_: None)

            def snapshot_writable(self, page):
                return page is not bench.front

            def release_snapshot(self, page):
                return page is not bench.front

            def present_snapshot(self, page):
                begin = NOW()
                bench.ffi.memmove(bench.shadow, page.pixels, SIZE)
                bench.front = page
                if bench.sample is not None:
                    bench.sample['flush'] += NOW() - begin
                bench.publish('snapshot')
                return True

        return SimpleNamespace(scanout=Scanout(), snapshot_scratch=self.scratch, drm_fd=None,
                               mode='host KMS substitute', flip_deadline=None, retry_deadline=None,
                               present=lambda **_: False, retry=lambda: None, service=lambda **_: False,
                               close=lambda: None, resume_flushes=lambda **_: None,
                               pause_flushes=lambda **_: False)

    def active_destination(self):
        if self.sample is None or self.app.current.key[1] != self.sample['tab']:
            return False
        return self.lv.screen_active()._pointer == self.app.current.root._pointer

    def refresh_started(self, _):
        self.refresh_at = NOW()

    def render_started(self, _):
        self.render_at = NOW()
        self.flush_at_start = self.sample['flush'] if self.sample else 0

    def render_ready(self, _):
        if self.active_destination() and self.draw_begin is not None:
            self.draw_ns = self.sample['end'] - self.draw_begin - (self.sample['flush'] - self.flush_at_start)

    def publish(self, source):
        if self.sample is None or 'end' in self.sample:
            return
        if source == 'lvgl':
            if not self.active_destination() or not self.activated:
                return
            self.draw_begin = self.render_at
        elif not self.switching:
            return
        self.sample['end'] = NOW()
        self.sample['source'] = source
        self.sample['frame'] = bytes(self.ffi.buffer(self.shadow, SIZE))

    def finish_update(self):
        sample = self.sample
        if sample is None or 'end' not in sample:
            return
        self.sample = None
        if self.profile_enabled:
            self.profiles[sample['tab']].disable()
        start, end = sample.pop('start'), sample.pop('end')
        frame = sample.pop('frame')
        if self.verify_pixels and sample['source'] == 'snapshot':
            # Redraw the same live widget tree before handling any new events.
            # The check's synthetic invalidation must not dirty the cached page.
            entry = self.app.snapshots.entries[self.app.current.key]
            dirty = getattr(entry, 'dirty', None)
            self.app.scr.invalidate()
            self.native.lv_refr_now(self.app.disp._pointer)
            if dirty is not None:
                entry.dirty = dirty
            reference = bytes(self.ffi.buffer(self.shadow, SIZE))
            bounds = ImageChops.difference(self.image(frame), self.image(reference)).getbbox()
            sample['pixel_diff'] = bounds
            if bounds is not None:
                self.save(sample['tab'] + '-mismatch-snapshot', frame)
                self.save(sample['tab'] + '-mismatch-live', reference)
        # LVGL RENDER_READY follows its final flush; the tap timestamp ends at flush.
        sample['draw'] = max(0, self.draw_ns)
        sample['refr_setup'] = max(0, self.render_at - self.refresh_at) if sample['source'] == 'lvgl' else 0
        for field in ('draw', 'flush', 'refr_setup', 'widgets', 'style', 'layout', 'projection', 'switch'):
            sample[field] /= 1e6
        sample['wall'] = (end - start) / 1e6
        self.frames.put((sample, frame))

    def instrument(self):
        ui, lv = self.ui, self.lv
        self.switching = self.activated = False
        self.render_at = self.refresh_at = 0
        self.draw_begin = None
        self.draw_ns = 0
        original = ui.App.show_view

        def show(app, view):
            measure = self.sample is not None and view[1] == self.sample['tab'] and view != app.view
            self.switching = measure
            start = NOW()
            if measure:
                rail = app.snapshots
                entry = rail.entries.get(view) if rail is not None else None
                screen = app.screens.get(view)
                self.sample['screen_ready'] = screen is not None
                self.sample['entry_ready'] = entry is not None
                if entry is not None and hasattr(entry, 'dirty'):
                    self.sample['dirty'] = entry.dirty
                    self.sample['revision'] = (entry.revision, screen.snapshot_revision)
                    self.sample['busy'] = bool(rail.view_busy(screen))
                    self.sample['current_parts'] = not app.parts_changed(screen)
            try:
                return original(app, view)
            finally:
                if measure:
                    self.activated = app.view == view
                    self.sample['switch'] += NOW() - start
                self.switching = False

        ui.App.show_view = show

        def timed(owner, name, category):
            fn = getattr(owner, name)

            def wrapped(*args, **kwargs):
                if self.sample is None:
                    return fn(*args, **kwargs)
                start = NOW()
                previous = self.phase
                if previous is not None:
                    self.sample[previous] += start - self.phase_at
                self.phase, self.phase_at = category, start
                try:
                    return fn(*args, **kwargs)
                finally:
                    end = NOW()
                    self.sample[category] += end - self.phase_at
                    self.phase, self.phase_at = previous, end

            setattr(owner, name, wrapped)

        timed(lv.obj, 'update_layout', 'layout')
        if self.profile_enabled:
            for cls in (lv.obj, lv.label, lv.image):
                timed(cls, '__init__', 'widgets')
            for name in vars(lv.obj):
                if name.startswith('set_style_') or name == 'remove_style_all':
                    timed(lv.obj, name, 'style')
            for name in ('st', 'gates', 'desired_view', 'parts_changed', 'refresh_parts', 'refresh_labels'):
                timed(ui.App, name, 'projection')

        # Measure retained root creation and initialization with snapshots disabled in the memory run.
        if self.measure_memory:
            for tab in TABS:
                fn = getattr(ui.App, 'scr_' + tab)

                def build(app, tab=tab, fn=fn):
                    start = rss_kib()
                    fn(app)
                    delta = rss_kib() - start
                    self.allocations[tab].append(delta)
                    self.memory_events.append((tab, start, start + delta))

                setattr(ui.App, 'scr_' + tab, build)
            fn = ui.App.refresh_parts

            def first_parts(app):
                view = app.current
                if hasattr(view, 'last_parts') and view.last_parts is None and view.key[1] in TABS:
                    start = rss_kib()
                    result = fn(app)
                    end = rss_kib()
                    self.allocations[view.key[1]].append(end - start)
                    self.memory_events.append((view.key[1] + '_parts', start, end))
                    return result
                return fn(app)

            ui.App.refresh_parts = first_parts

        timer = lv.timer_handler

        def handle():
            result = timer()
            self.finish_update()
            return result

        lv.timer_handler = handle

    def attach(self, app):
        self.app = app
        observe = getattr(app.pointer, 'on_report', None)
        if hasattr(app.pointer, 'on_report'):
            def report(sample):
                if sample is not None and not sample[2]:
                    self.start_sample()
                if observe is not None:
                    observe(sample)
            app.pointer.on_report = report
        else:
            # The old driver has no raw report hook. Mark the fd read in App.run.
            wait = app.ui_wake.wait

            def ready(pointer, drm, delay):
                result = wait(pointer, drm, delay)
                if pointer in result and self.armed is not None:
                    self.start_sample()
                return result

            app.ui_wake.wait = ready

    def start_sample(self):
        if self.armed is None:
            return
        tab, injected = self.armed
        self.armed = None
        self.activated = False
        self.phase = None
        self.draw_begin, self.draw_ns = None, 0
        self.sample = dict(tab=tab, start=injected, flush=0, widgets=0, style=0, layout=0,
                           projection=0, switch=0, dispatch=(NOW() - injected) / 1e6)
        if self.profile_enabled:
            if tab not in self.profiles:
                self.profiles[tab] = cProfile.Profile()
            self.profiles[tab].enable()

    def take(self, writer, tab, show=True):
        from queued_pointer import ABS_X, ABS_Y, BTN_TOUCH, EV_ABS, EV_KEY, EV_SYN, INPUT_EVENT, SYN_REPORT

        x, y = TABS[tab]

        def send(down, stamp):
            seconds, micros = divmod(stamp // 1000, 1_000_000)
            os.write(writer, b''.join(INPUT_EVENT.pack(seconds, micros, *event) for event in (
                (EV_ABS, ABS_X, W - x), (EV_ABS, ABS_Y, H - y), (EV_KEY, BTN_TOUCH, down),
                (EV_SYN, SYN_REPORT, 0))))

        send(True, NOW())
        time.sleep(.055)
        stamp = NOW()
        self.armed = (tab, stamp)
        send(False, stamp)
        try:
            sample, raw = self.frames.get(timeout=3)
        except queue.Empty as error:
            raise AssertionError(f'{tab} did not present, active={self.app.view}, armed={self.armed}, '
                                 f'sample={self.sample and list(self.sample)}') from error
        assert sample['tab'] == tab
        if show:
            print(f'{tab:9} {sample["wall"]:7.3f} ms  {sample["source"]}', flush=True)
        return sample, raw

    @staticmethod
    def image(raw):
        return Image.frombytes('RGB', (W, H), raw, 'raw', 'BGRX').transpose(Image.Transpose.ROTATE_180)

    def save(self, filename, pixels):
        self.image(pixels).save(self.out / (filename + '.png'))


def drive(bench, writer, args):
    app = bench.app
    if args.cold:
        time.sleep(.4)
    else:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and not (app.moon.files_ready and app.view == ('browse', 'home')):
            time.sleep(.02)
        assert app.moon.files_ready, 'The local Moonraker catalog did not load'
        time.sleep(args.warm)
    if args.idle:
        main_clock = time.pthread_getcpuclockid(threading.main_thread().ident)
        start, cpu, ui_cpu = time.monotonic(), time.process_time(), time.clock_gettime(main_clock)
        rss = rss_kib()
        time.sleep(args.idle)
        (bench.out / 'idle.json').write_text(json.dumps(dict(seconds=time.monotonic() - start,
                                                             cpu=time.process_time() - cpu,
                                                             ui_cpu=time.clock_gettime(main_clock) - ui_cpu,
                                                             rss_start=rss, rss_end=rss_kib())))
    rows = []
    saved_snapshots = set()
    for trial in range(args.trials):
        for tab in tuple(TABS)[1:]:
            for dest in (tab, 'home'):
                sample, pixels = bench.take(writer, dest)
                sample.update(trial=trial, from_tab='home' if dest == tab else tab)
                rows.append(sample)
                if trial == 0:
                    bench.save(dest + '-first-' + tab, pixels)
                if sample['source'] == 'snapshot' and dest not in saved_snapshots:
                    bench.save(dest + '-snapshot', pixels)
                    saved_snapshots.add(dest)
                time.sleep(args.gap)
        if trial == 0 and not args.cold:
            # Capture settled frames separately, then allow the same warm window before timing.
            for tab in (*tuple(TABS)[1:], 'home'):
                bench.take(writer, tab, show=False)
                time.sleep(.6)
                bench.save(tab, bytes(bench.ffi.buffer(bench.shadow, SIZE)))
            time.sleep(args.warm)
    (bench.out / 'samples.json').write_text(json.dumps(rows, indent=2))
    if bench.memory_events:
        (bench.out / 'rss.json').write_text(json.dumps(bench.memory_events, indent=2))
    for tab, profile in bench.profiles.items():
        profile.dump_stats(bench.out / f'{tab}.pstats')
        with (bench.out / f'{tab}.txt').open('w') as dest:
            pstats.Stats(profile, stream=dest).strip_dirs().sort_stats('cumulative').print_stats(55)
    summary = {}
    for tab in TABS:
        samples = [s for s in rows if s['tab'] == tab]
        if not samples:
            continue
        summary[tab] = {key: round(statistics.median(s[key] for s in samples), 4)
                        for key in ('wall', 'dispatch', 'switch', 'widgets', 'style', 'layout',
                                    'projection', 'refr_setup', 'draw', 'flush')}
        summary[tab]['p95'] = sorted(s['wall'] for s in samples)[(95 * len(samples) + 99) // 100 - 1]
        summary[tab]['hits'] = sum(s['source'] == 'snapshot' for s in samples)
        summary[tab]['count'] = len(samples)
        summary[tab]['snapshot_pixel_checks'] = sum('pixel_diff' in s for s in samples)
        summary[tab]['snapshot_pixel_mismatches'] = sum(s.get('pixel_diff') is not None for s in samples)
    (bench.out / 'summary.json').write_text(json.dumps(summary, indent=2))
    assert all(row.get('pixel_diff') is None for row in rows), 'Snapshot differs from a forced live redraw'
    if args.freshness:
        check_freshness(bench, writer)


def check_freshness(bench, writer):
    app = bench.app
    settings = ('browse', 'settings')
    time.sleep(6)
    assert app.snapshots is not None and settings in app.snapshots.entries
    _, previous = bench.take(writer, 'settings')
    time.sleep(.2)
    bench.take(writer, 'home')
    time.sleep(5)
    assert not app.snapshots.entries[settings].dirty, 'Settings cache needs a clean starting frame'
    config = bench.out / 'capture.json'
    temporary = config.with_suffix('.next')
    scenario = json.loads(config.read_text())
    scenario['status'] = {'extruder': {'temperature': 86}}
    temporary.write_text(json.dumps(scenario))
    temporary.replace(config)
    deadline = time.monotonic() + 2
    while app.moon.state.get('extruder', {}).get('temperature') != 86:
        assert time.monotonic() < deadline, 'Fake nozzle telemetry did not publish'
        time.sleep(.005)
    sample, current = bench.take(writer, 'settings')
    assert app.current.cache['tb_n'] == '86°'
    # The nozzle value is stable by the first destination frame.
    crop = (373, 8, 429, 56)
    difference = ImageChops.difference(bench.image(previous).crop(crop), bench.image(current).crop(crop)).getbbox()
    assert difference is not None
    bench.save('settings-freshness-before', previous)
    bench.save('settings-freshness-after', current)
    (bench.out / 'freshness.json').write_text(json.dumps(dict(label='86°', sample=sample), indent=2))


def main():
    args = arguments()
    source, out = args.app.resolve(), args.out.resolve()
    out.mkdir(parents=True)
    appdir = out / 'app'
    appdir.mkdir()
    # Use exact source and app assets, filling only the panel-provided fonts and host snapshot ABI.
    for item in source.iterdir():
        if item.name in ('fonts', 'fx_snapshot.so', 'hero_tint_worker', '__pycache__', 'artifacts', 'boot-assets', 'cache'):
            continue
        if item.is_dir():
            shutil.copytree(item, appdir / item.name)
        else:
            shutil.copyfile(item, appdir / item.name)
    fonts = source / 'fonts'
    shutil.copytree(fonts if fonts.is_dir() else HOST / 'run/fonts', appdir / 'fonts')
    shutil.copytree(FIXTURE / 'gcodes', out / 'gcodes')
    (appdir / 'fx_snapshot.so').symlink_to(SCRATCH / 'perf/instant-nav/build/host/fx_snapshot.so')
    (out / 'capture.json').write_text('{"plain": false}')
    (out / 'cache').mkdir()
    fifo = out / 'input.fifo'
    os.mkfifo(fifo)
    os.environ.update(KOBRA_CAPTURE_DIR=str(out), KOBRA_DIM_AFTER='180',
                      KOBRA_ADAPTIVE_RAM=args.adaptive, KOBRA_INSTANT_NAV='0' if args.no_snapshots else '1',
                      KOBRA_TRANSITION='cut', KOBRA_LVGL_STOCK='1', KOBRA_CACHE=str(out / 'cache'),
                      KOBRA_CJK_FONT=str(HOST / 'NotoSansHans-Medium.otf'), KOBRA_LOG_PATH=str(out / 'app.log'),
                      KOBRA_INTEG_FIXTURE_GCODES=str(out / 'gcodes'))
    for flag in ('KOBRA_BOOT_PID', 'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_DEMO',
                 'KOBRA_TAB', 'KOBRA_FADE', 'KOBRA_INSTANT_NAV_EFFECT'):
        os.environ.pop(flag, None)
    sys.path[:0] = [str(appdir), str(FIXTURE / 'tools'), str(HOST / 'pylv')]
    from panel_design_fixture import server
    with server(out, 0) as fixture:
        os.environ['KOBRA_MOONRAKER'] = f'http://127.0.0.1:{fixture.server_port}'
        proxy = mp.get_context('fork').Process(target=fixture.serve_forever, daemon=True)
        proxy.start()
    try:
        with chdir(appdir):
            run_app(args, appdir, out, fifo)
    finally:
        proxy.terminate()
        proxy.join()
    assert not (out / 'posts.log').exists(), 'Rail navigation unexpectedly issued a command'
    assert 'Traceback' not in (out / 'app.log').read_text(), out / 'app.log'


def run_app(args, appdir, out, fifo):
    import lvgl as lv
    rotate = logging.handlers.RotatingFileHandler
    try:
        logging.handlers.RotatingFileHandler = lambda _, **kwargs: logging.FileHandler(out / 'app.log')
        import main as ui
    finally:
        logging.handlers.RotatingFileHandler = rotate
    import moon
    from queued_pointer import QueuedPointer

    if hasattr(ui, 'Foreground'):
        ui.Foreground.set_nice = lambda *_: None
    moon.GCODES = str(out / 'gcodes')
    moon.CACHE = str(out / 'cache')
    ui.CJK = str(HOST / 'NotoSansHans-Medium.otf')
    disk_usage = shutil.disk_usage

    def storage(path):
        if os.fspath(path) == moon.GCODES:
            return SimpleNamespace(free=40_000_000_000)
        return disk_usage(path)

    ui.shutil.disk_usage = storage

    def network(client):
        net = {'ssid': 'Lab', 'ip': '192.0.2.147', 'signal': -51}
        if client.net != net:
            client.net = net
            client.notify()

    moon.Moon._read_net = network
    ui.HERE = str(appdir)
    ui.App.backlight = ui.App.reset_touch_axes = ui.App.keep_stock_paused = lambda *_: None
    ui.App.reboot = ui.App.to_stock = lambda *_: None
    ui.clock = lambda *_: '10:42 AM'
    shutil.copyfile(SCRATCH / 'design/assets/src-fonts/MaterialIcons-Regular.ttf', out / 'material-icons.ttf')
    ui.ICONS = str(out / 'material-icons.ttf')
    bench = Bench(lv, ui, out, args)
    lv.linux_fbdev_create = bench.display
    lv.linux_fbdev_set_file = lambda *_: None
    ui.App.create_display_pipeline = lambda self: bench.pipeline(self)
    ui.App.create_pointer = lambda self: QueuedPointer(lv, self.disp, W, H, self.wake_on_press,
                                                       path=fifo, grab=False)
    bench.instrument()
    writer = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
    app = ui.App()
    bench.attach(app)
    errors = []

    def work():
        try:
            drive(bench, writer, args)
        except BaseException as error:
            errors.append(error)
        finally:
            ui.stop_requested()
            app.ui_wake.notify()

    driver = threading.Thread(target=work, daemon=True)
    driver.start()
    try:
        app.run()
        driver.join()
        if errors:
            raise errors[0]
    finally:
        os.close(writer)


if __name__ == '__main__':
    main()

