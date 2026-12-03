"""Run the archived app and Home gate with native host LVGL and a DRM event pipe."""
import ctypes as ct
from http.server import ThreadingHTTPServer
import importlib.util
import json
import mmap
import os
from pathlib import Path
import runpy
import signal
import struct
import sys
from tempfile import TemporaryFile
from threading import Event, Thread, Timer, get_ident
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit


root, host_lvgl, icons, arm_name, arm_effect, companions = map(Path, sys.argv[1:])
effect = arm_effect.name
interactive = os.environ.get('FX60_HOST_VALIDATE_NAV') == '1'
controls_delay = os.environ.get('FX60_HOST_CONTROLS_DELAY')
expect_cut = arm_name.name == 'candidate' and os.environ.get('FX60_HOST_EXPECT_CUT') == '1'
boot_case = os.environ.get('FX60_HOST_BOOT_CASE')
fade_trials = int(os.environ.get('FX60_HOST_FADE_TRIALS', '0'))
slide_trials = int(os.environ.get('FX60_HOST_SLIDE_TRIALS', '0'))
inject_fade_miss = os.environ.get('FX60_HOST_INJECT_FADE_MISS') == '1'
freshness = os.environ.get('FX60_HOST_FRESHNESS') == '1'
idle_seconds = float(os.environ.get('FX60_HOST_IDLE_SECONDS', '0'))
idle_lean = os.environ.get('FX60_HOST_IDLE_LEAN') == '1'
live_rail = int(os.environ.get('FX60_HOST_LIVE_RAIL', '0'))
rail_telemetry = os.environ.get('FX60_HOST_RAIL_TELEMETRY') == '1'
arm, tools = root / arm_name, root / 'tools'
design_fixture = (fade_trials or slide_trials or live_rail or idle_seconds
                  or (expect_cut and (tools / 'panel_design_fixture.py').is_file()))
comparison = (root / 'compare-pipelines').exists()
engine = ('pipelined' if arm_name.name == 'base' else 'primed') if comparison else (
    'neon' if arm_name.name == 'candidate' else 'serial')
os.chdir(arm)
sys.path[:0] = [str(host_lvgl), str(arm), str(tools)]
os.environ.update(KOBRA_APP_LOG_PATH=str(root / f'{arm_name}-boot.log'), KOBRA_LVGL_STOCK='1',
                  KOBRA_MOONRAKER='http://127.0.0.1:7199', KOBRA_INSTANT_NAV_EFFECT=effect,
                  KOBRA_TRANSITION=effect, FX60_FIXTURE_GCODES=str(root / 'gcodes'))
for key in ('KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_SPLASH_SHOWN', 'KOBRA_TAB'):
    os.environ.pop(key, None)
if expect_cut:
    os.environ['KOBRA_FADE'] = 'cut'
else:
    os.environ.pop('KOBRA_FADE', None)
import fbdev_180
import kms_display as kms
import lvgl as lv
import main
import moon
if design_fixture:
    import panel_design_fixture as fixture
else:
    import panel_l8_fixture as fixture
import queued_pointer
import rp


WIDTH, HEIGHT, BYTES = 800, 480, 800 * 480 * 4
PERIOD = 13_120_000
ffi, native = lv.ffi, lv._lvgl
draw = ffi.new('uint8_t[]', BYTES)
start = time.monotonic_ns()
trace = root / f'{arm_name}-boot.trace'
errors = []
first_queued, offline_completed = Event(), Event()
startup_observations = []
controls = SimpleNamespace(app=None, starting=False, activated=Event(), repaired=Event(),
                           presses=[], actions=[])
cut = SimpleNamespace(page=None, selected=Event())
probe = SimpleNamespace(app=None, device=None, started=None, crop=None, shown={})
fixtures = root / 'input.fifo'
if not fixtures.exists():
    os.mkfifo(fixtures)
keeper = os.open(fixtures, os.O_RDWR | os.O_NONBLOCK)


class EmulatedDrm(kms.Display):
    def __init__(self):
        self.fd, self.write_fd = os.pipe2(os.O_NONBLOCK)
        self.original = SimpleNamespace(crtc_id=42)
        self.library = SimpleNamespace(drmModePageFlip=self.page_flip, drmModeRmFB=lambda *_: None)
        self.selected = self.pending = None
        self.pages = {}
        probe.device = self

    def create_buffer(self):
        fb = 70 + len(self.pages)
        page = self.pages[fb] = mmap.mmap(-1, BYTES)
        return fb, fb, WIDTH * 4, page

    def remember_console(self):
        pass

    def page_flip(self, _fd, _crtc, fb, _flags, _pointer):
        assert self.pending is None and fb != self.selected and fb in self.pages
        self.pending = fb
        first = not first_queued.is_set()
        sequence = time.monotonic_ns() // PERIOD + 1
        if first and boot_case == 'pending':
            sequence += 4
        if controls.starting:
            # Phase the first Controls flip to make the 280 ms case start
            # before the endpoint on the emulated 76.22 Hz timing.
            sequence += 1
            controls.starting = False
        due = sequence * PERIOD

        def complete():
            if self.write_fd is None:
                return
            self.selected, self.pending = fb, None
            if probe.crop is not None:
                probe.shown[sequence & 0xffffffff] = screen_pixels(self.pages[fb], probe.crop)
            if fb == cut.page:
                cut.selected.set()
            sec, nsec = divmod(due, 1_000_000_000)
            os.write(self.write_fd, struct.pack('=IIQIIII', 2, 32, 0, sec, nsec // 1000,
                                               sequence & 0xffffffff, 42))

        Timer(max(0, due - time.monotonic_ns()) / 1e9, complete).start()
        first_queued.set()
        return 0

    def read_crtc(self, crtc):
        assert crtc == 42
        return SimpleNamespace(buffer_id=self.selected)

    def close_handle(self, _handle):
        pass

    def restore(self):
        os.close(self.write_fd)
        self.write_fd = None


@ffi.callback('uint32_t(void)')
def clock():
    return (time.monotonic_ns() - start) // 1_000_000


def host_display():
    native.lv_tick_set_cb(clock)
    obj = lv.display_create(WIDTH, HEIGHT)
    obj.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    obj.set_buffers(draw, None, BYTES, lv.DISPLAY_RENDER_MODE.PARTIAL)
    return obj


def no_boot_handoff():
    raise AssertionError('No-player startup tried to hand off boot scanout')


def observed_startup(self, event):
    initial = not self.first_frame_rendered
    if initial and boot_case == 'pending':
        scanout = self.display_pipeline.scanout
        assert scanout._pending is not None
        producer = SimpleNamespace(slots=2, next_frame=lambda t: next_frame_on_pending())
        if arm_name.name == 'candidate':
            assert not scanout.start_transition(producer, next_frame_on_pending, prime=True)
        else:
            assert not scanout.start_transition(producer, next_frame_on_pending)
        startup_observations.append('declined while initial event unread')
    result = startup_frame(self, event)
    if initial and self.first_frame_rendered:
        offline_completed.set()
        startup_observations.append('initial CRTC completion')
    return result


def next_frame_on_pending(*_):
    raise AssertionError('Pager tried to paint while the first Offline flip was pending')


class StartupProxy(fixture.Handler):
    def do_GET(self):
        if boot_case and urlsplit(self.path).path == '/printer/objects/query':
            gate = first_queued if boot_case == 'pending' else offline_completed
            if not gate.wait(.5):
                raise AssertionError('Archived app did not queue the first frame before Moon connected')
            if not offline_completed.is_set():
                startup_observations.append('Moon HTTP ready with initial completion unread')
        return super().do_GET()


def fake_snapshot(scanout):
    fb, handle, pitch, mapping = scanout._device.create_buffer()
    page = kms.Page(fb, handle, pitch, ffi.from_buffer('uint8_t[]', mapping))
    snapshot = kms.Snapshot(page, os.open('/dev/null', os.O_RDONLY), mapping)
    scanout._snapshots.append(snapshot)
    return snapshot


def host_companion(path, *args, **kwargs):
    if isinstance(path, str) and Path(path).name in ('libinstant_fx.so', 'fx_snapshot.so'):
        path = str(companions / Path(path).name)
    return cdll(path, *args, **kwargs)


def host_controls_view(self, view):
    controls.app = self
    if view != ('browse', 'controls') or self.view == view:
        return show_view(self, view)
    controls.starting = True
    controls.nav_start = time.monotonic_ns()
    result = show_view(self, view)
    if self.view == view and self.snapshots.pipelined_active:
        self.scr.invalidate()
        lv.refr_now(self.disp)
        assert self.display_pipeline._paused and self.display_pipeline._redraw
        controls.activated.set()
    return result


def host_cut_view(self, view):
    if view != ('browse', 'files') or self.view == view:
        return show_view(self, view)
    entry = self.snapshots.entries[view]
    cut.page = entry.page.page.fb_id
    result = show_view(self, view)
    assert self.snapshots.effect == 'cut' and self.snapshots.transition is None
    return result


def host_controls_press(self, timestamp_us):
    active = self.snapshots is not None and self.snapshots.pipelined_active
    reject = reject_press(self, timestamp_us)
    if self.view == ('browse', 'controls'):
        controls.presses.append((active, reject))
    return reject


def host_controls_service(self):
    result = display_service(self)
    if result and controls.activated.is_set():
        controls.repaired.set()
    return result


def fake_moon_action(_moon, action, **values):
    if action != 'versions':  # Prebuilding Settings may start its GET-only version probe.
        controls.actions.append((action, values))


def host_input_event(kind, code, value):
    seconds, us = divmod(time.monotonic_ns() // 1000, 1_000_000)
    return queued_pointer.INPUT_EVENT.pack(seconds, us, kind, code, value)


def host_pointer(self):
    uses_monotonic = hasattr(queued_pointer, 'EVIOCSCLOCKID')
    with patch.object(queued_pointer.fcntl, 'ioctl') as ioctl:
        pointer = queued_pointer.QueuedPointer(lv, self.disp, WIDTH, HEIGHT, self.wake_on_press,
                                               path=fixtures, grab=False)
    if uses_monotonic:
        ioctl.assert_called_once_with(pointer.fd, queued_pointer.EVIOCSCLOCKID,
                                      struct.pack('@i', time.CLOCK_MONOTONIC))
        assert pointer.monotonic_reports
        rp.ev = host_input_event
    return pointer


def wait_for(condition, label, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return
        time.sleep(.01)
    raise AssertionError(f'Timed out waiting for {label}')


def screen_pixels(page, crop):
    x, y, width, height = crop
    x = WIDTH - x - width
    return b''.join(page[(row * WIDTH + x) * 4:(row * WIDTH + x + width) * 4]
                    for row in range(HEIGHT - y - height, HEIGHT - y))


def check_freshness(panel, recorder, touch_input):
    probe.started = time.monotonic_ns()
    firmware = {'plain': True, 'status': {}}
    cases = (
        ('extruder', 'temperature', 86, 'tb_n', '86°', (373, 8, 56, 48)),
        # UX1 places the Home status caption below the title.
        ('print_stats', 'state', 'complete', 'home_status', 'Finished', (138, 34, 112, 24)),
    )
    for obj, name, value, key, text, crop in cases:
        recorder.event('fade-ready', since=time.monotonic_ns(), source='home', tab='files', timeout=20)
        device = probe.device
        assert probe.app.current.cache.get(key) != text
        before = screen_pixels(device.pages[device.selected], crop)
        panel.run_sample(recorder, touch_input, 'files', 1)

        firmware['status'].setdefault(obj, {})[name] = value
        path = fixture.design.CONFIG
        pending = path.with_suffix('.next')
        pending.write_text(json.dumps(firmware))
        pending.replace(path)
        wait_for(lambda: probe.app.moon.state.get(obj, {}).get(name) == value, f'{obj}.{name} publication')

        probe.shown.clear()
        probe.crop = crop
        try:
            since = time.monotonic_ns()
            assert panel.run_sample(recorder, touch_input, 'home', 2, allow_cache_miss=True) is None
            asserted_miss = recorder.event('cache-miss', since, tab='home')
            assert asserted_miss['parts_changed'] and 0 in asserted_miss['changed_parts'], asserted_miss
            flip = recorder.event('cut-presented', since, tab='home')
            assert probe.shown[flip['sequence']] != before, (obj, name, flip)
            assert probe.app.current.cache.get(key) == text, probe.app.current.cache.get(key)
            print(f'Fresh {obj}.{name}={value}: stale Home snapshot rejected and first Home scanout shows {text}')
        finally:
            probe.crop = None


def idle_sample():
    def warmed():
        app = probe.app
        return (app is not None and app.first_frame_rendered and app.view == ('browse', 'home')
                and app.moon.state.get('online') and app.printmode.lean == idle_lean
                and not app.printmode.shed_pending and (idle_lean or app.rail_cache_ready()))

    wait_for(warmed, 'warm Home in the requested print mode', timeout=45)
    time.sleep(2)

    def memory():
        return {name: int(value.split()[0]) for name, value in
                (line.split(':', 1) for line in Path('/proc/self/smaps_rollup').read_text().splitlines() if ':' in line)
                if name in ('Pss', 'Rss')}

    before = memory()
    start_wall, start_cpu, start_ui = time.monotonic_ns(), time.process_time_ns(), time.clock_gettime_ns(ui_clock)
    time.sleep(idle_seconds)
    span = time.monotonic_ns() - start_wall
    cpu = (time.process_time_ns() - start_cpu) * 100 / span
    ui = (time.clock_gettime_ns(ui_clock) - start_ui) * 100 / span
    after = memory()
    assert warmed() and not probe.app.dimmed
    assert (probe.app.memory_budget is None) == (os.environ.get('KOBRA_ADAPTIVE_RAM', '0') == '0')
    print(json.dumps(dict(event='cache-key-idle', arm=arm_name.name, lean=idle_lean, span_s=span / 1e9,
                          cpu_pct=cpu, ui_cpu_pct=ui, rss_kib=(before['Rss'], after['Rss']),
                          pss_kib=(before['Pss'], after['Pss']))))


def controls_replay(panel):
    deadline = time.monotonic() + 12
    target = ('browse', 'controls')
    while time.monotonic() < deadline:
        app = controls.app
        if app is not None and app.snapshots is not None:
            snapshots = app.snapshots
            entry, screen = snapshots.entries.get(target), app.screens.get(target)
            if (entry is not None and screen is not None and entry.screen is screen
                    and not getattr(entry, 'dirty', False) and not snapshots.backend.busy):
                break
        time.sleep(.01)
    else:
        raise RuntimeError('Controls did not get a retained snapshot')
    panel.POINTS.update(controls=(52, 286), preset=(555, 238))
    with fixtures.open('wb', buffering=0) as evdev:
        tap = panel.Touch(evdev)
        tap.tap('controls')
        assert controls.activated.wait(2), 'Controls did not start the retained-screen slide'
        delay = int(controls_delay) / 1000
        time.sleep(max(0, controls.nav_start / 1e9 + delay - time.monotonic()))
        tap.tap('preset')
        assert controls.repaired.wait(2), 'Dropped refresh did not repaint on resume'
        assert controls.presses == [(True, True)], controls.presses
        assert not controls.actions, controls.actions
        assert reject_press(controls.app, controls.app.snapshots.finished_press_us - 1)
        wall, wall_ns = time.time, time.time_ns
        shift = 3600 if getattr(controls.app.pointer, 'monotonic_reports', False) else 0
        with patch.object(time, 'time', side_effect=lambda: wall() - shift), \
                patch.object(time, 'time_ns', side_effect=lambda: wall_ns() - shift * 1_000_000_000):
            tap.tap('preset')
            end = time.monotonic() + 2
            while time.monotonic() < end and not controls.actions:
                time.sleep(.01)
        if shift:
            assert controls.app.snapshots.finished_press_us is None
    assert controls.presses == [(True, True), (False, False)], controls.presses
    assert len(controls.actions) == 1 and controls.actions[0][1].get('script') == 'M104 S220', controls.actions
    print(f'{controls_delay} ms into Controls slide: press consumed, forced redraw repaired, next tap reached the fake action')
    if shift:
        print('The first tap after a one-hour wall-clock rollback reached the visible control and cleared the gate')


def stop_after_ready():
    try:
        if idle_seconds:
            idle_sample()
            return
        if live_rail:
            from joint_session import touch as report_touch
            import live_rail_host as replay_module
            wait_for(lambda: probe.app is not None and probe.app.first_frame_rendered,
                     'presented Home', timeout=20)
            replay = replay_module.install(probe.app, kms, screen_pixels)
            with fixtures.open('wb', buffering=0) as evdev:
                contact = 900

                def touch(tab, row):
                    nonlocal contact
                    contact += 1
                    x, y = replay_module.POINTS[tab]
                    report_touch(evdev, x, y, True, contact)
                    try:
                        time.sleep(.045)
                    finally:
                        row['up'] = time.monotonic_ns()
                        report_touch(evdev, x, y, False, 0)

                replay.run(touch, wait_for, live_rail, arm_name.name == 'candidate')
            return
        end = time.monotonic() + 18
        while time.monotonic() < end:
            if trace.is_file():
                emitted = trace.read_text()
                if '"event": "ready"' in emitted and (not boot_case or '"connected": true' in emitted):
                    break
            time.sleep(.01)
        else:
            raise RuntimeError('No confirmed Home frame')
        if interactive:
            spec = importlib.util.spec_from_file_location('joint_session', tools / 'joint-session.py')
            panel = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(panel)
            guard = SimpleNamespace(check=lambda: None)
            child = SimpleNamespace(poll=lambda: None)
            recorder = panel.Trace(trace, child, guard)
            if not (fade_trials or slide_trials or expect_cut):
                recorder.event('warm', timeout=10)
            if controls_delay is not None:
                controls_replay(panel)
            elif expect_cut:
                recorder.event('fade-ready', since=time.monotonic_ns(), source='home', tab='files', timeout=20)
                with fixtures.open('wb', buffering=0) as evdev:
                    panel.Touch(evdev).tap('files')
                    assert cut.selected.wait(2), 'Fade preference did not present the retained Files snapshot'
                print('Fade preference presented the retained Files snapshot as a single KMS cut')
            else:
                with fixtures.open('wb', buffering=0) as evdev:
                    touch_input = panel.Touch(evdev)
                    if fade_trials:
                        panel.sample_fades(recorder, touch_input, count=fade_trials,
                                           allow_cache_miss=inject_fade_miss, max_attempts=fade_trials + 2)
                        if freshness:
                            check_freshness(panel, recorder, touch_input)
                    else:
                        for i in range(1, (slide_trials or 2) + 1):
                            source, tab = ('home', 'files') if i % 2 else ('files', 'home')
                            if slide_trials:
                                recorder.event('slide-ready', since=time.monotonic_ns(),
                                               source=source, tab=tab, timeout=20)
                            run = panel.run_sample(recorder, touch_input, tab, i)
                            if not slide_trials:
                                recorder.event('settled', run=run, timeout=10)
                        if not slide_trials and not (root / 'fade-only').exists():
                            panel.run_sample(recorder, touch_input, 'files', 3, interrupted=True)
            recorder.stream.close()
    except Exception as error:
        errors.append(error)
    finally:
        os.kill(os.getpid(), signal.SIGTERM)


sysfs = {'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'}


class Sysfs:
    def __truediv__(self, key):
        return SimpleNamespace(read_text=lambda: sysfs[key])


lv.linux_fbdev_create = host_display
lv.linux_fbdev_set_file = lambda *_: None
main.App.create_pointer = host_pointer
main.App.backlight = main.App.reset_touch_axes = lambda *args: None
main.finish_boot_player = no_boot_handoff
startup_frame = main.App.startup_frame
if boot_case:
    main.App.startup_frame = observed_startup
if freshness or idle_seconds or live_rail:
    def observe_app(self, event):
        probe.app = self
        return startup_frame(self, event)

    main.App.startup_frame = observe_app
if controls_delay is not None:
    show_view, reject_press = main.App.show_view, main.App.reject_transition_press
    display_service = fbdev_180.DisplayPipeline.service
    main.App.show_view, main.App.reject_transition_press = host_controls_view, host_controls_press
    fbdev_180.DisplayPipeline.service = host_controls_service
    moon.Moon.send = fake_moon_action
if expect_cut:
    assert interactive and effect == 'fade'
    show_view = main.App.show_view
    main.App.show_view = host_cut_view
main.ICONS = str(icons)
kms.Display, kms.available_kib, kms.cma_released_kib = EmulatedDrm, lambda: 90 * 1024, lambda: 32 * 1024
cdll = ct.CDLL
if interactive:
    kms.Scanout.allocate_snapshot = fake_snapshot
    kms.Snapshot.sync = lambda *_, **__: None
    ct.CDLL = host_companion
    if engine != 'serial':
        import ui_transition
        ui_transition.__file__ = str(root / 'host-neon' / arm_name / 'ui_transition.py')
if design_fixture:
    assert interactive and effect == ('slide' if slide_trials or live_rail else 'fade')
    fixture.design.ROOT = root
    fixture.design.CONFIG = root / 'host-design-fake.json'
    config = {'plain': True}
    if idle_lean:
        config.update(status={'idle_timeout': {'state': 'Printing'}}, lean_telemetry_start=time.monotonic())
    fixture.design.CONFIG.write_text(json.dumps(config))
    if rail_telemetry:
        started, status = time.monotonic(), fixture.status

        def live_status(config):
            result = status(config)
            tick = int((time.monotonic() - started) * 1.5)
            result['extruder']['temperature'] = 23 + tick % 40
            result['heater_bed']['temperature'] = 25 + tick % 15
            return result

        fixture.status = live_status
    if inject_fade_miss:
        from instant_nav import RailSnapshots

        original_candidate = RailSnapshots.candidate
        injected = Event()

        def candidate_with_one_miss(self, previous, screen, parts_changed, stamp):
            entry = original_candidate(self, previous, screen, parts_changed, stamp)
            if entry is not None and screen.key == ('browse', 'home') and not injected.is_set():
                injected.set()
                return None
            return entry

        RailSnapshots.candidate = candidate_with_one_miss
else:
    fixture.CONFIG = root / 'host-boot-fake.json'
    fixture.CONFIG.write_text(json.dumps(dict(status=fixture.exercise.STATUS, metrics=True)))
write_text = Path.write_text


def host_pid(path, data, *args, **kwargs):
    if str(path) == '/tmp/fx60-rga/app.pid':
        return write_text(root / f'{arm_name}-boot.pid', data)
    return write_text(path, data, *args, **kwargs)


with ThreadingHTTPServer(('127.0.0.1', 0), StartupProxy) as proxy, TemporaryFile() as fb:
    Thread(target=proxy.serve_forever, daemon=True).start()
    moon.BASE = f'http://127.0.0.1:{proxy.server_port}'
    fb.truncate(BYTES)
    launch = time.monotonic_ns()
    ui_clock = time.pthread_getcpuclockid(get_ident())
    Thread(target=stop_after_ready, daemon=True).start()
    sys.argv[:] = [str(tools / 'joint-app.py'), str(trace), effect, engine]
    with patch.object(fbdev_180, 'Path', lambda _path: Sysfs()), \
            patch.object(fbdev_180, 'open', return_value=fb, create=True), patch.object(Path, 'write_text', host_pid):
        if expect_cut:
            # Skip the benchmark wrapper's animation-only timing assertions.
            sys.argv[3] = 'cut'
        if idle_seconds or live_rail:
            class TestPriority(main.UiPriority):
                def __init__(self):
                    super().__init__(boost=False)
                    self.base = 0

            main.UiPriority = TestPriority
            main.App.keep_stock_paused = lambda _app: None
            signal.signal(signal.SIGTERM, main.stop_requested)
            main.App().run()
        else:
            runpy.run_path(sys.argv[0], run_name='__main__')
    proxy.shutdown()

os.close(keeper)
if errors:
    raise RuntimeError((errors, trace.read_text() if trace.exists() and not idle_seconds else '',
                        (root / f'{arm_name}-boot.log').read_text()))
if idle_seconds or live_rail:
    sys.exit(0)
rows = [json.loads(line) for line in trace.read_text().splitlines()]
ready = [row for row in rows if row['event'] == 'ready']
assert len(ready) == 1, (rows, (root / f'{arm_name}-boot.log').read_text())
ready = ready[0]
elapsed = (ready['frame_ns'] - launch) / 1e6
assert 0 < elapsed < 20000 and ready['pages'] == 3 and ready['fb'] >= 70, ready
print(f'{arm_name}: archived Home REFR_READY confirmed CRTC framebuffer {ready["fb"]} at '
      f'{elapsed:.2f} ms, DRM sequence {ready["sequence"]}, no boot player')
if fade_trials:
    timed = [row for row in rows if probe.started is None or row['ns'] < probe.started]
    completed = [row for row in timed if row['event'] == 'complete']
    misses = [row for row in timed if row['event'] == 'cache-miss']
    assert len(completed) == fade_trials and len(misses) == int(inject_fade_miss)
    assert all(not row['watchdog'] and row['frames'][0]['slot'] == 1 and row['frames'][-1]['slot'] == 17
               for row in completed)
    if inject_fade_miss:
        cuts = [row for row in rows if row['event'] == 'cut-presented']
        assert len(cuts) == 1 and cuts[0]['tab'] == 'home'
        nav = [row for row in rows if row['event'] == 'nav']
        tabs = ['files' if i % 2 == 0 else 'home' for i in range(fade_trials + 1)]
        assert [row['tab'] for row in nav] == tabs
        assert nav[1]['ns'] <= misses[0]['ns'] < cuts[0]['ns'] < nav[2]['ns']
        print(f'{fade_trials} committed fades after one confirmed Home cut, no watchdog cuts')
    else:
        print(f'{fade_trials} committed fades, no cache misses or watchdog cuts')
if boot_case:
    assert 'initial CRTC completion' in startup_observations, startup_observations
    if boot_case == 'pending':
        assert 'declined while initial event unread' in startup_observations
        assert 'Moon HTTP ready with initial completion unread' in startup_observations
    print(f'{arm_name}: {boot_case} startup: {", ".join(startup_observations)}')
if interactive and controls_delay is None and not expect_cut:
    print(f'{arm_name}: both directions of {effect} reached the confirmed endpoint')
    if comparison:
        for row in (r for r in rows if r['event'] == 'complete' and r['run'] in (1, 2)):
            p = row['phases']
            assert not p['initially_pending'] and not p['initially_prepared'], p
            queued = row['frames'][0]['queued_ns']
            assert (queued < p['activate_enter_ns']) == (engine == 'primed'), p
            assert p['pager_enter_ns'] <= p['first_next_enter_ns'] <= p['first_next_return_ns'] <= queued
            assert (p['first_next_enter_ns'] < p['pager_return_ns']) == (engine == 'primed'), p
            print(json.dumps(dict(event='prime-phase', engine=engine, effect=effect, tab=row['tab'],
                                  preparation_ms=(p['pager_enter_ns'] - row['begin_ns']) / 1e6,
                                  producer_init_ms=(p['producer_init_return_ns'] - p['producer_init_enter_ns']) / 1e6,
                                  pager_enter_to_next_ms=(p['first_next_enter_ns'] - p['pager_enter_ns']) / 1e6,
                                  first_paint_ms=(p['first_next_return_ns'] - p['first_next_enter_ns']) / 1e6,
                                  queue_to_flip_ms=(p['first_flip_ns'] - queued) / 1e6,
                                  queue_before_activate=queued < p['activate_enter_ns'])))
