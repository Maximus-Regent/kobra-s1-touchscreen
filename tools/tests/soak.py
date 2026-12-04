#!/usr/bin/env python3
"""Soak the real App on Linux with host LVGL and an in-process Moonraker."""
import argparse
from collections import Counter
import gc
import json
import logging
import math
import os
from pathlib import Path
import socket
from statistics import mean
import sys
import tempfile
import threading
import time
import tracemalloc

from host_app import host_lvgl, stage_app

HERE = Path(__file__).resolve().parent
PROC = Path('/proc/self')
FILE = 'Soak 00.gcode'
FILES = [{'path': f'Soak {i:02}.gcode', 'size': 100_000, 'modified': float(100 - i)}
         for i in range(12)]
RAIL = {'home': 44, 'filament': 124, 'files': 204, 'controls': 284, 'settings': 436}


class Clock:
    def __init__(self):
        self.ms = int(time.monotonic() * 1000)
        self.epoch = time.time() - time.monotonic()

    def monotonic(self):
        return self.ms / 1000

    def monotonic_ns(self):
        return self.ms * 1_000_000

    def time(self):
        return self.epoch + self.monotonic()

    def __getattr__(self, name):
        return getattr(time, name)


class Printer:
    """Socket-pair WebSocket server and HTTP fixture. All printer calls stay in-process."""

    def __init__(self, moon, clock):
        self.clock = clock
        self.command_error = moon.MoonError
        self.lock = threading.RLock()
        self.client = None
        self.online = True
        self.connections = 0
        self.posts = Counter()
        self.unexpected = None
        self.state = {
            'webhooks': {'state': 'ready'}, 'idle_timeout': {'state': 'Idle'},
            'print_stats': {'state': 'standby', 'filename': '', 'print_duration': 0},
            'heaters': {'available_heaters': ['extruder', 'heater_bed']},
            'virtual_sdcard': {'progress': 0}, 'toolhead': {'homed_axes': 'xyz'},
            'extruder': {'temperature': 24, 'target': 0},
            'heater_bed': {'temperature': 21, 'target': 0},
            'gcode_move': {'speed_factor': 1.0},
            'mmu': {'action': 'Idle', 'gate': 0, 'filament': 'Loaded', 'num_gates': 4,
                    'ttg_map': [0, 1, 2, 3], 'reason_for_pause': '',
                    'gate_color': ['777777', '666666', '555555', '444444'],
                    'gate_material': ['PLA'] * 4, 'gate_status': [1] * 4},
        }
        transport = moon.WebSocket
        printer = self

        class Client(transport):
            @classmethod
            def connect(cls, _base):
                with printer.lock:
                    if not printer.online:
                        raise OSError('fixture offline')
                    left, right = socket.socketpair()
                    right.settimeout(1)
                    client = cls(left, client=True)
                    client.peer = transport(right, client=False)
                    printer.client = client
                    printer.connections += 1
                    return client

            def send_json(self, message):
                with printer.lock:
                    assert message['method'] == 'printer.objects.subscribe', message
                    self.peer.send_json({'id': message['id'], 'result': {
                        'status': printer.state, 'eventtime': clock.monotonic()}})

            def send(self, opcode, payload=b''):
                with printer.lock:
                    assert opcode == moon.PING, opcode
                    self.peer.send(moon.PONG, payload)

            def close(self):
                with printer.lock:
                    super().close()
                    self.peer.close()
                    printer.client = None

        moon.WebSocket = Client
        moon._req = self.request
        moon.Moon._read_net = lambda _moon: None

    def link(self, online):
        with self.lock:
            self.online = online
            if not online and self.client is not None:
                self.client.peer.sock.shutdown(socket.SHUT_RDWR)

    def update(self, **changes):
        with self.lock:
            for name, fields in changes.items():
                self.state[name] = dict(self.state.get(name, {}), **fields)
            if self.online and self.client is not None:
                self.client.peer.send_json({'method': 'notify_status_update',
                                           'params': [changes, self.clock.monotonic()]})

    def request(self, path, method='GET', params=None, **_):
        with self.lock:
            if not self.online:
                raise OSError('fixture offline')
            if method == 'POST':
                self.posts[path] += 1
                if path == '/printer/print/start':
                    self.update(print_stats={'state': 'printing', 'filename': params['filename'],
                                             'info': {'current_layer': 0, 'total_layer': 100}},
                                idle_timeout={'state': 'Printing'})
                elif path in ('/printer/print/pause', '/printer/print/resume'):
                    self.update(print_stats={'state': 'paused' if path.endswith('pause') else 'printing'})
                elif path == '/printer/gcode/script':
                    script = params['script']
                    if script.startswith('M220 S'):
                        self.update(gcode_move={'speed_factor': int(script[6:]) / 100})
                    elif script == 'G1 X-1 F6000':
                        raise self.command_error('Must home axis first')
                    elif script not in ('G90', 'G91'):
                        self.reject(method, path, params)
                else:
                    self.reject(method, path, params)
                result = 'ok'
            elif path.startswith('/printer/objects/query?'):
                result = {'status': self.state.copy()}
            elif path == '/server/files/list':
                result = FILES
            elif path == '/server/files/metadata':
                result = {'estimated_time': 1800, 'layer_count': 100, 'filament_type': 'PLA'}
            elif path == '/server/history/list':
                result = {'jobs': []}
            elif path == '/machine/device_power/devices':
                result = {'devices': [{'device': 'chamber_light', 'status': 'on'}]}
            elif path == '/printer/info':
                result = {'software_version': 'Fixture', 'rinkhals_version': 'Fixture'}
            else:
                self.reject(method, path, params)
            return {'result': result}

    def reject(self, method, path, params):
        self.unexpected = method, path, params
        raise AssertionError(self.unexpected)


class Errors(logging.Handler):
    """Keep the first traceback, even if the App catches it or rotates its log."""

    first = None

    def record(self, error):
        if self.first is None:
            self.first = str(error)

    def emit(self, record):
        if record.exc_info is not None:
            self.record(record.exc_info[1])


class Workload:
    def __init__(self, base, work):
        stage_app(work, base)
        for key in tuple(os.environ):
            if key.startswith('KOBRA_') and key != 'KOBRA_HOST_LVGL':
                del os.environ[key]
        os.environ.update(KOBRA_LVGL_STOCK='1', KOBRA_PRINTMODE='1', KOBRA_ADAPTIVE_RAM='1',
                          KOBRA_HERO_TINT_WORKER='0', KOBRA_INSTANT_NAV='0', KOBRA_TAB='home',
                          KOBRA_DIM_AFTER='60', KOBRA_CACHE=str(work / 'cache'),
                          KOBRA_MOONRAKER='http://127.0.0.1:1')
        sys.path.insert(0, os.environ['KOBRA_HOST_LVGL'])
        import lvgl
        rotate = lvgl.display.set_rotation
        self.ui, moon, self.lv = host_lvgl(work)
        lvgl.display.set_rotation = rotate
        import heap_trim
        import hero3d
        import idle_work
        import memory_budget
        import printmode
        import ui_motion
        import ui_type

        self.clock = Clock()
        for module in (self.ui, moon, printmode, ui_motion, heap_trim, hero3d):
            module.time = self.clock
        idle_work.monotonic = ui_type.monotonic = self.clock.monotonic
        self.errors = Errors()
        logging.getLogger().addHandler(self.errors)
        sys.unraisablehook = lambda error: self.errors.record(error.exc_value)
        threading.excepthook = lambda error: self.errors.record(error.exc_value)
        self.printer = Printer(moon, self.clock)
        self.ui.App.create_display_pipeline = lambda _app: None
        self.ui.backlight_can_ramp = lambda: True
        self.ui.Foreground.set_nice = lambda *_: None

        from queued_pointer import INPUT_EVENT, QueuedPointer

        self.input_event = INPUT_EVENT
        self.read_fd, self.write_fd = os.pipe()
        self.ui.App.create_pointer = lambda app: QueuedPointer(
            self.lv, app.disp, 800, 480, app.wake_on_press,
            path=f'/proc/self/fd/{self.read_fd}', grab=False)
        self.pressed = False
        self.tracking = 0
        self.headroom = 64 * 1024
        memory_budget.available_kib = lambda: self.headroom
        memory_budget.rss_kib = lambda: 30 * 1024
        memory_budget.psi_avg10 = lambda: 0
        memory_budget.MemoryBudget.start = lambda *_: None
        self.app = self.ui.App()
        self.wait(lambda: self.app.moon.files_ready and self.printer.connections > 0, 'initial catalog')

        from thumb_cache import PIXEL_BYTES, files_cache_name

        # Exercise mmap, tile bindings and pressure eviction with real cache entries.
        for index, record in enumerate(self.app.moon.files):
            pixels = bytes((30 + index * 12, 70, 130, 255)) * (PIXEL_BYTES // 4)
            self.app.files_thumbs.flash.store(files_cache_name(moon.file_revision(record)), pixels)
        assert self.app.screens[self.ui.BROWSE_VIEWS['home']].hero3d is not None

    def pump(self, ms, step=16):
        while ms:
            tick = min(ms, step)
            self.clock.ms += tick
            self.lv.tick_inc(tick)
            self.app.handle_wake()
            self.lv.timer_handler()
            if self.app._wake_pending:
                self.app.service_display_wake()
            ms -= tick

    def wait(self, predicate, label):
        deadline = time.monotonic() + 5
        while not predicate():
            if time.monotonic() >= deadline:
                raise AssertionError(f'Timed out waiting for {label}; view={self.app.view!r}, '
                                     f'notice={self.app.moon.notice!r}')
            self.pump(16)
            time.sleep(.002)

    def report(self, x, y, pressed):
        events = [(3, 0x35, 800 - x), (3, 0x36, 480 - y)]
        if pressed != self.pressed:
            self.tracking += int(pressed)
            events.append((3, 0x39, self.tracking if pressed else -1))
        events.append((0, 0, 0))
        sec, ms = divmod(self.clock.ms, 1000)
        data = b''.join(self.input_event.pack(sec, ms * 1000, *event) for event in events)
        written = os.write(self.write_fd, data)
        assert written == len(data), written
        self.pressed = pressed
        self.app.read_touch()

    def tap(self, x, y):
        self.report(x, y, True)
        self.pump(48)
        self.report(x, y, False)
        self.pump(272)

    def view(self, key):
        expected = self.ui.BROWSE_VIEWS.get(key) or self.ui.VIEWS[key]
        assert self.app.view == expected and self.app.failed_view is None, (expected, self.app.view)

    def rail(self, tab):
        self.tap(52, RAIL[tab])
        self.view(tab)

    def print_state(self, state):
        screen = {'printing': 'print', 'paused': 'print', 'complete': 'done'}.get(state)
        expected = self.ui.VIEWS[screen] if screen else self.ui.BROWSE_VIEWS['home']
        self.wait(lambda: self.app.pstate() == state and self.app.view == expected, state)
        self.pump(80)

    def pressure(self, available, level):
        self.headroom = available * 1024
        budget = self.app.memory_budget
        self.pump(1000, step=100)
        budget.sample(self.clock.monotonic())
        self.app.handle_wake(self.ui.MEMORY_CHANGED)
        self.pump(400, step=40)
        assert budget.level == level and self.app.memory_pressure == bool(level), budget.level

    def cycle(self):
        app = self.app
        printer = self.printer
        self.view('home')
        self.pump(12_000, step=250)
        assert not app.printmode.lean, (vars(app.printmode), app.moon.state)
        self.rail('filament')
        self.rail('settings')
        self.rail('controls')
        self.tap(375, 100)   # Move tab
        assert app.ctl_tab == 'move', app.ctl_tab
        self.tap(425, 260)   # Fake jog failure opens the command error dialog.
        self.wait(lambda: app.toast_modal, 'Move error dialog')
        self.tap(8, 8)
        assert not app.toast_modal
        self.rail('files')
        self.wait(lambda: len(app.files_thumbs.ready) >= 6, 'visible Files thumbnails')
        assert app.files_page == 0
        self.tap(752, 96)
        assert app.files_page == 1
        for x in range(240, 561, 40):
            self.report(x, 196, True)
            self.pump(32)
        self.report(560, 196, False)
        self.pump(384)
        assert app.files_page == 0 and app.current.files_drag_x == 0 and not app.modal_open()
        self.wait(lambda: app.meta(FILE) and app.meta(FILE).get('time'), 'metadata')
        self.tap(235, 210)
        assert app.start_file == FILE and app.view == ('browse', 'start'), (app.start_file, app.view)
        slot_row_y = getattr(self.ui, 'CHOICE_Y', 312)
        self.tap(400, slot_row_y + 32)
        assert app.overlay_scroll is not None
        self.tap(12, 12)
        assert not app.modal_open()
        self.tap(250, 428)   # Start print
        self.print_state('printing')
        self.view('print')
        assert app.progress() == 0
        etas = set()
        for progress in range(0, 101, 5):
            printer.update(print_stats={'print_duration': progress * 19 + progress % 7,
                                        'info': {'current_layer': progress, 'total_layer': 100}},
                           virtual_sdcard={'progress': progress / 100},
                           extruder={'temperature': 215 + progress % 4, 'target': 215},
                           heater_bed={'temperature': 60 + progress % 3, 'target': 60})
            self.wait(lambda: app.progress() == progress / 100, f'{progress}% progress')
            self.pump(600, step=60)
            if progress > 0:
                # Moon publishes raw state before sending the UI wake. Yield
                # to that worker if the virtual clock outruns its notification.
                self.wait(lambda: app.cache.get('pct') == progress, f'painted {progress}%')
                etas.add(app.cache.get('run_sub'))
            if progress == 20:
                self.tap(520, 432)   # Tune
                assert app.overlay is not None
                speed = 1.0 if printer.state['gcode_move']['speed_factor'] != 1.0 else 1.25
                self.tap(510 if speed == 1.25 else 400, 220)
                self.wait(lambda: app.st().get('gcode_move', {}).get('speed_factor') == speed, 'Tune speed')
                assert not app.modal_open()
                self.tap(130, 432)   # Pause
                self.print_state('paused')
                self.tap(130, 432)   # Resume
                self.print_state('printing')
            if progress == 55:
                printer.update(print_stats={'state': 'paused'},
                               mmu={'gate_status': [0, 1, 1, 1], 'filament': 'Unloaded',
                                    'reason_for_pause': 'Filament runout on slot 1'})
                self.print_state('paused')
                assert app.moon.runout_status(app.st())[:2] == (True, 0)
                resume_count = printer.posts['/printer/print/resume']
                app.act('resume', what='Resume')
                assert app.pending_kind() != 'resume' and printer.posts['/printer/print/resume'] == resume_count
                printer.update(mmu={'gate_status': [1] * 4, 'filament': 'Loaded'})
                self.wait(lambda: app.moon.runout_status(app.st())[2], 'replacement spool')
                app.act('resume', what='Resume')
                self.print_state('printing')
                printer.update(mmu={'reason_for_pause': ''})
        assert len(etas) > 1, etas
        printer.update(print_stats={'state': 'complete'}, idle_timeout={'state': 'Idle'},
                       extruder={'target': 0}, heater_bed={'target': 0})
        self.print_state('complete')
        self.view('done')
        self.tap(700, 432)   # Done returns Home.
        self.view('home')
        printer.update(print_stats={'state': 'standby', 'filename': '', 'print_duration': 0},
                       virtual_sdcard={'progress': 0}, extruder={'temperature': 24},
                       heater_bed={'temperature': 21})
        self.print_state('standby')
        self.pump(62_000, step=250)
        assert app.dimmed and app.brightness.level == self.ui.DIM_LEVEL
        self.tap(52, RAIL['files'])
        assert not app.dimmed and not app._wake_pending
        self.view('home')   # Wake consumes the tap.

        for sustained in (False, True):
            connections = printer.connections
            printer.link(False)
            self.wait(lambda: app.moon.offline_since is not None, 'disconnect')
            if sustained:
                def offline():
                    app.moon.retry_connection()
                    return not app.moon.state.get('online')
                self.wait(offline, 'repeated disconnect')
                self.pump(5000, step=100)
                self.view('offline')
            printer.link(True)
            app.moon.retry_connection()
            self.wait(lambda: (printer.connections > connections and app.moon.offline_since is None
                               and app.moon.state.get('online') and not app.moon.state.get('stale')), 'reconnect')
            self.pump(250)
            self.view('home')
        self.pressure(43, 1)
        self.pressure(39, 2)
        self.pressure(64, 0)
        self.pump(12_000, step=125)
        assert not app.modal_open() and not app.dimmed and not app.moon.notice
        self.view('home')
        assert app.pointer.error is None, app.pointer.error
        assert printer.unexpected is None, printer.unexpected
        assert self.errors.first is None, self.errors.first


def lv_counts(driver):
    lv = driver.lv
    native = lv._lvgl
    null = lv.ffi.NULL
    pointers = set()

    @lv.ffi.callback('lv_obj_tree_walk_cb_t')
    def visit(obj, _context):
        pointers.add(obj)
        return 0   # LV_OBJ_TREE_WALK_NEXT

    # NULL walks every screen on every display. Include the display layers
    # explicitly because some LVGL builds keep them outside the screen list.
    native.lv_obj_tree_walk(null, visit, null)
    for layer in (native.lv_display_get_layer_top, native.lv_display_get_layer_sys,
                  native.lv_display_get_layer_bottom):
        root = layer(driver.app.disp._pointer)
        if root != null and root not in pointers:
            native.lv_obj_tree_walk(root, visit, null)
    timers = 0
    timer = native.lv_timer_get_next(null)
    while timer != null:
        timers += 1
        timer = native.lv_timer_get_next(timer)
    return len(pointers), timers


def proc_fields(name, kib=False):
    result = {}
    for line in (PROC / name).read_text().splitlines():
        key, _, value = line.partition(':')
        fields = value.split()
        if (kib and fields[-1:] == ['kB']) or key in ('VmRSS', 'Threads'):
            result[key] = int(fields[0])
    return result


def sample(driver, cycle, start, baseline, sink):
    gc.collect()
    elapsed = time.monotonic() - start
    traced, _ = tracemalloc.get_traced_memory()
    trace_overhead = tracemalloc.get_tracemalloc_memory()
    status = proc_fields('status')
    objects, timers = lv_counts(driver)
    refs = Counter(type(obj).__name__ for obj in driver.lv._objects.values())
    types = Counter(f'{type(obj).__module__}.{type(obj).__qualname__}' for obj in gc.get_objects())
    metrics = {
        'rss_kib': status['VmRSS'], 'traced_bytes': traced,
        'trace_overhead_bytes': trace_overhead,
        'gc_objects': sum(types.values()), 'gc_other_objects': sum(types.values()) - refs['point'],
        'lv_objects': objects, 'lv_timers': timers,
        'lv_refs': sum(refs.values()), 'lv_point_refs': refs['point'],
        'lv_other_refs': sum(refs.values()) - refs['point'],
        'fds': len(os.listdir(PROC / 'fd')) - 1, 'threads': status['Threads'],
    }
    # Capture before loading/comparing snapshots to bound the observer's working set.
    rollup = proc_fields('smaps_rollup', kib=True)
    snapshot = tracemalloc.take_snapshot()
    snapshot = snapshot.filter_traces((tracemalloc.Filter(False, str(HERE / '*')),
                                       tracemalloc.Filter(False, tracemalloc.__file__)))
    growth = []
    if baseline.exists():
        for diff in snapshot.compare_to(tracemalloc.Snapshot.load(str(baseline)), 'lineno'):
            if diff.size_diff > 0:
                frame = diff.traceback[0]
                growth.append(dict(file=Path(frame.filename).name, line=frame.lineno,
                                   bytes=diff.size_diff, blocks=diff.count_diff))
                if len(growth) == 10:
                    break
    else:
        snapshot.dump(str(baseline))
    row = dict(kind='sample', cycle=cycle, seconds=round(elapsed, 3), metrics=metrics,
               smaps_rollup_kib=rollup, gc_types=types, ref_types=refs, trace_growth=growth)
    print(json.dumps(row, sort_keys=True), file=sink, flush=True)
    print(f'{elapsed:8.1f}s cycle {cycle}: RSS {metrics["rss_kib"]} KiB, '
          f'LVGL {objects} objects / {timers} timers, {metrics["lv_refs"]} refs', file=sys.stderr, flush=True)


def fit(xs, ys):
    """Least squares trend per wall hour and fitted change over the sampled interval."""
    xbar = mean(xs)
    centered = [x - xbar for x in xs]
    sxx = sum(x * x for x in centered)
    ybar = mean(ys)
    slope = sum(x * (y - ybar) for x, y in zip(centered, ys)) / sxx
    residuals = [y - ybar - slope * x for x, y in zip(centered, ys)]
    se = math.sqrt(sum(r * r for r in residuals) / max(1, len(xs) - 2) / sxx)
    return slope * 3600, se * 3600, slope * (xs[-1] - xs[0])


# Allow allocator and asynchronous cache noise over one short run. Gate the
# binding separately so its small retained wrappers can't hide in RSS noise.
CHECK_LIMITS = {'rss_kib': 4096, 'smaps.Anonymous': 4096, 'traced_bytes': 1024 * 1024,
                'gc_other_objects': 128, 'lv_objects': 8, 'lv_other_refs': 16, 'lv_point_refs': 4,
                'fds': 0, 'threads': 0, 'lv_timers': 0}


def summarize(output, check):
    with output.open() as source:
        samples = [json.loads(line) for line in source]
    xs = [row['seconds'] for row in samples]
    series = {}
    for prefix, group in (('', 'metrics'), ('smaps.', 'smaps_rollup_kib'),
                          ('gc.', 'gc_types'), ('refs.', 'ref_types')):
        keys = set().union(*(row[group] for row in samples))
        series.update({prefix + key: [row[group].get(key, 0) for row in samples]
                       for key in keys})
    trends = {}
    failures = []
    for name, values in sorted(series.items()):
        slope, error, change = fit(xs, values)
        noise_floor = 64 if name == 'rss_kib' or name.startswith('smaps.') else 1
        if name in ('traced_bytes', 'trace_overhead_bytes'):
            noise_floor = 4096
        trending = slope > 3 * error and change >= noise_floor
        trends[name] = dict(start=values[0], end=values[-1], low=min(values), high=max(values),
                            per_hour=round(slope, 3), stderr_per_hour=round(error, 3), flagged=trending)
        if check and name in CHECK_LIMITS:
            limit = CHECK_LIMITS[name]
            if (limit == 0 and max(values) != values[0]) or (limit > 0 and trending and change > limit):
                failures.append(name)
    print(json.dumps(dict(kind='summary', cycles=samples[-1]['cycle'], seconds=xs[-1],
                          samples=len(samples), trends=trends, failures=failures), sort_keys=True))
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app', type=Path, default=HERE.parents[1] / 'app', help='App directory to run')
    parser.add_argument('--seconds', type=float, help='minimum measured wall time for a diagnostic run')
    parser.add_argument('--every', type=int, help='sample every N complete cycles (default: 12, or 2 in --check)')
    parser.add_argument('--check', action='store_true', help='run the 150-second host regression with growth limits')
    parser.add_argument('--output', type=Path, help='write raw JSONL samples to a new file')
    args = parser.parse_args()
    if not args.check and args.seconds is None:
        parser.error('choose --check or set --seconds for a timed soak')
    seconds = args.seconds if args.seconds is not None else 150
    every = args.every if args.every is not None else (2 if args.check else 12)
    if not math.isfinite(seconds) or seconds <= 0 or every <= 0:
        parser.error('duration and sample interval must be positive')
    if not os.environ.get('KOBRA_HOST_LVGL'):
        parser.error('set KOBRA_HOST_LVGL to the directory containing the host lvgl package')
    if not (PROC / 'smaps_rollup').is_file():
        parser.error('Linux /proc/self/smaps_rollup is required')
    os.nice(19)
    with tempfile.TemporaryDirectory(prefix='kobra-soak-') as scratch:
        work = Path(scratch)
        output = args.output or work / 'samples.jsonl'
        driver = Workload(args.app.resolve(), work)
        baseline = work / 'baseline.traces'
        tracemalloc.start()
        with output.open('x') as sink:
            for _ in range(3):
                driver.cycle()
            start = time.monotonic()
            cycle = 0
            sample(driver, cycle, start, baseline, sink)
            while True:
                driver.cycle()
                cycle += 1
                elapsed = time.monotonic() - start
                done = elapsed >= seconds and cycle >= 4 * every
                if cycle % every == 0 or done:
                    sample(driver, cycle, start, baseline, sink)
                if done:
                    break
        tracemalloc.stop()
        failures = summarize(output, args.check)
        if failures:
            raise SystemExit('Soak growth limits exceeded for ' + ', '.join(failures))


if __name__ == '__main__':
    main()
