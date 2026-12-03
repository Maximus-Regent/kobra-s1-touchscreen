"""Replay the extracted Printmode app with LVGL and a loopback-only fake printer."""
from collections import Counter
from collections import OrderedDict
from contextlib import contextmanager
from ctypes import memset
import json
import logging.handlers
import math
import mmap
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'app'), str(ROOT / 'tools'), '/home/z/design-host/pylv']
ADDRESS = '127.0.0.23'
PORT = 7199
IDLE = {
    'print_stats': {'state': 'standby'},
    'idle_timeout': {'state': 'Idle'},
    'extruder': {'target': 0},
    'heater_bed': {'target': 0},
    'mmu': {'action': 'Idle'},
}


def emit(**fields):
    print(json.dumps(fields), flush=True)


@contextmanager
def override(owner, name, value):
    original = getattr(owner, name)
    setattr(owner, name, value)
    try:
        yield
    finally:
        setattr(owner, name, original)


def publish(*, event=None, down=False, **status):
    path = ROOT / 'fixture.next'
    path.write_text(json.dumps({'live_print': True, 'fixture_start': time.monotonic(), 'status': status,
                                'event': event, 'down': down}))
    path.replace(ROOT / 'fixture.json')


def serve():
    from http.server import ThreadingHTTPServer
    import fakemoon

    class EventSocket(fakemoon.FakeSocket):
        sent = None

        def _local(self, config, now):
            if (event := config.get('event')) and self.sent != event:
                params = [{'action': 'create_file', 'item': {'root': 'gcodes', 'path': 'test.gcode'}}]
                self.down.send_json({'jsonrpc': '2.0', 'method': event, 'params': params})
                self.sent = event
            return super()._local(config, now)

    fakemoon.FakeSocket = EventSocket

    class ReadOnly(fakemoon.H):
        def do_POST(self):
            raise AssertionError('Unexpected write to fake Moonraker')

        do_DELETE = do_POST

        def handle(self):
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError):
                pass

    with ThreadingHTTPServer((ADDRESS, PORT), ReadOnly) as server:
        server.serve_forever()


def policy_table():
    from unittest.mock import patch

    from printmode import PrintMode
    from ui_priority import activity_mode

    base = {'online': True, 'webhooks': {'state': 'ready'},
            'heaters': {'available_heaters': ['extruder', 'heater_bed']}, **IDLE}
    rows = [
        ('standby', {}, False, 'idle'),
        ('complete', {'print_stats': {'state': 'complete'}}, False, 'idle'),
        ('cancelled', {'print_stats': {'state': 'cancelled'}}, False, 'idle'),
        ('error with firmware ready', {'print_stats': {'state': 'error'}}, False, 'idle'),
        ('dryer only', {'mmu_machine': {'unit_0': {'dryer_status': 'start'}}}, False, 'idle'),
        ('printing', {'print_stats': {'state': 'printing'}}, False, 'print'),
        ('paused', {'print_stats': {'state': 'paused'}}, False, 'print'),
        ('G-code during standby', {'idle_timeout': {'state': 'Printing'}}, False, 'active'),
        ('hot end preheat', {'extruder': {'target': 225}}, False, 'active'),
        ('heated bed', {'heater_bed': {'target': 60}}, False, 'active'),
        ('additional heater', {'heaters': {'available_heaters': ['chamber']},
                               'chamber': {'target': 45}}, False, 'active'),
        ('pending start or local filament', {}, True, 'active'),
        ('remote MMU operation', {'mmu': {'action': 'Loading'}}, False, 'active'),
        ('stale', {'stale': True}, False, 'unknown'),
        ('offline', {'online': False}, False, 'unknown'),
        ('missing heater', {'extruder': {}}, False, 'unknown'),
        ('missing timeout', {'idle_timeout': {}}, False, 'unknown'),
    ]
    for label, changes, pending, expected in rows:
        observed = activity_mode(base | changes, pending)
        assert observed == expected, (label, observed, expected)
        mode = PrintMode()
        mode.observe(observed, 100)
        assert mode.target(109.999)
        assert mode.target(110) == (expected != 'idle')
        emit(case=label, activity=observed, mode='rich' if expected == 'idle' else 'lean')
    mode = PrintMode()
    mode.observe('idle', 0)
    mode.observe('unknown', 7)
    mode.observe('idle', 8)
    assert mode.target(17.999) and not mode.target(18)
    mode.switch(False)
    mode.observe('idle', 19, memory_event_at=19)
    assert mode.lean_requested(19) and mode.shed_pending and mode.speculative
    assert not mode.target(19)
    mode.shed_pending = False
    mode.observe('idle', 27, memory_event_at=27)
    mode.shed_pending = False
    assert mode.lean_requested(36.999) and not mode.lean_requested(37)
    with patch.dict(os.environ, {'KOBRA_PRINTMODE': '0'}):
        mode = PrintMode()
        mode.observe('print', 0)
        assert not mode.target(0) and mode.speculative


def memory():
    keys = {'Rss', 'Pss', 'Pss_Anon', 'Pss_File', 'Pss_Shmem', 'Private_Dirty', 'Shared_Clean'}
    return {key: int(value.split()[0]) for line in Path('/proc/self/smaps_rollup').read_text().splitlines()
            for key, _, value in (line.partition(':'),) if key in keys}


def model_scanout(app, lv, counters):
    from kms_display import Page, Scanout, SIZE, STRIDE, Snapshot

    scanout = Scanout.__new__(Scanout)
    scanout._ffi = lv.ffi
    scanout._device = SimpleNamespace(fd=-1, library=SimpleNamespace(drmModeRmFB=lambda *args: 0),
                                      close_handle=lambda _: None)
    scanout._front = scanout._pending = scanout._transition = None
    scanout._writable = scanout._prepared = None
    scanout._snapshots = []

    def allocate():
        number = counters['allocations'] = counters['allocations'] + 1
        fd = os.memfd_create('printmode-host-snapshot')
        os.ftruncate(fd, SIZE)
        mapping = mmap.mmap(fd, SIZE)
        page = Page(number, number, STRIDE, lv.ffi.from_buffer('uint8_t[]', mapping))
        snapshot = Snapshot(page, fd, mapping)
        snapshot.sync = lambda **kwargs: None
        scanout._snapshots.append(snapshot)
        return snapshot

    def present_snapshot(page):
        assert page in scanout._snapshots
        counters['cuts'] += 1
        scanout._front = page.page
        return True

    scanout.allocate_snapshot = allocate
    scanout.present_snapshot = present_snapshot
    app.display_pipeline.scanout = scanout
    app.display_pipeline.snapshot_scratch = None
    return scanout


def test_lean_drags(app, ui, hero):
    assert app.pstate() == 'printing' and app.printmode.lean
    app.browse = True
    app.nav('home')
    assert app.active_home_hero() is hero
    lv = ui.lv
    start = hero.frame, hero.bank, hero.variant, hero.return_due
    point = 100

    def read(destination):
        destination._pointer[0].x = point

    def reject_redraw(*args, **kwargs):
        raise AssertionError('Hero drew during a Lean drag')

    with override(hero, 'touch', SimpleNamespace(get_point=read)), override(hero, '_present', reject_redraw):
        for event, point in ((lv.EVENT_CODE.PRESSED, 100), (lv.EVENT_CODE.PRESSING, 160),
                             (lv.EVENT_CODE.PRESSING, 300), (lv.EVENT_CODE.RELEASED, 330)):
            lv._lvgl.lv_obj_send_event(hero.image._pointer, event.value, lv.ffi.NULL)
            assert not hero.pressed and hero.timer is None
    assert start == (hero.frame, hero.bank, hero.variant, hero.return_due)

    records = [dict(path=f'page-test-{index}.gcode', modified=index, size=1000) for index in range(18)]
    with override(app.moon, 'files', records), override(app, 'sorted_files', lambda: records):
        app.files_page = 0
        app.nav('files')
        assert app.view == ('browse', 'files')
        view = app.current
        view.files_drag_surface.get_parent().get_coords(app.files_viewport_area)
        area = app.files_viewport_area._pointer[0]
        y = (area.y1 + area.y2) // 2
        start_x = area.x2 - 10
        end_x = area.x1 + 10
        app.start_contact(start_x, y, time.monotonic_ns() // 1000)
        assert app.contact.files_view is view
        with override(app, 'touch_pressed', lambda: True), override(app, 'point', lambda: (end_x, y)):
            app.finish_contact(None)
        offset = view.files_drag_x
        assert offset < 0, 'The Files surface did not track the drag'
        app.release_contact(time.monotonic_ns() // 1000)
        app.finish_contact(None)
        assert app.files_page == 1 and view.files_drag_x == 0
        assert view.files_drag_surface._pointer not in ui.MOTION.tracks
        rows, visible = app.files_thumbs._window
        assert len(rows) == visible == 6 and not app.files_thumbs.allow_read_ahead
    app.browse = False
    app.render()
    emit(phase='lean_drags', hero_frame_delta=0, hero_redraws=0, files_drag_offset=offset,
         files_page=1, files_release_offset=0, files_coast=False, visible_files=visible)


def exercise(app, ui, thumbnail, counters, updates, baseline):
    from instant_nav import RailSnapshots

    def step():
        delay = ui.lv.timer_handler()
        if app.ui_wake.fd in app.ui_wake.wait(app.pointer.fd, None, min(delay, 50)):
            app.ui_wake.drain()
            app.request_update()

    def until(predicate, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            step()
            if predicate():
                return
        raise AssertionError(('timed out', app.view, app.ui_priority.mode, app.moon.state, counters))

    def run(seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            step()

    if not baseline:
        until(lambda: not app.printmode.lean)
        assert app.ui_priority.level == 0
        idle_seconds = time.monotonic() - app.printmode.idle_since
        assert 10 <= idle_seconds < 10.5, idle_seconds
        hero = app.active_home_hero()
        assert hero is not None and hero.ok
        # The rich turntable has a real native-LVGL timer and changes frames.
        until(lambda: hero.timer is not None and hero.frame > 0)
        emit(phase='turntable', hero_frame=hero.frame, hero_phase=hero.phase)
        until(lambda: app.snapshots is not None and len(app.snapshots.entries) == 5)
        rail = app.snapshots
        assert rail.neon is not None and rail.allow_effect()
        app.kms_loop_running = True
        first_entry = next(iter(rail.entries.values()))
        previous = SimpleNamespace(key=next(key for key in rail.keys if key != first_entry.screen.key))
        effects = []
        for effect in ('slide', 'fade'):
            rail.effect = effect
            with override(rail, 'start_neon', lambda *_: effects.append((rail.effect, rail.can_prime())) or True):
                assert rail.start(previous, first_entry)
        assert effects == [('slide', True), ('fade', True)]
        emit(phase='rich', nice=app.ui_priority.level, idle_seconds=idle_seconds,
             rail_entries=len(rail.entries), hero_frame=hero.frame, hero_phase=hero.phase, effects=effects)

        files = app.files_thumbs
        cache = ui._thumb_cache
        # Fill the admitted three-page cache and eight 256x256 previews at their real sizes.
        for idx in range(18):
            files.ready[idx] = bytearray(b'X' * thumbnail.PIXEL_BYTES)
        for idx in range(8):
            size = 256 * 256 * 4
            pixels = ui.lv.ffi.new('uint8_t[]', b'X' * size)
            source = thumbnail.image_descriptor(ui.lv, pixels, 256, 256, ui.lv.COLOR_FORMAT.ARGB8888)
            cache.entries[idx] = SimpleNamespace(pixels=pixels, source=source, users=0)
            cache.bytes += size
        del pixels, source
        cache.entries = OrderedDict(cache.entries)
        before = memory()
        preview_bytes = cache.bytes
        thumbs_bytes = len(files.ready) * thumbnail.PIXEL_BYTES
        snapshots_before = len(rail.entries)
        blocks_before = sys.getallocatedblocks()
        trim_samples = []
        trim = app.heap_trim.trim

        def observed_trim(pad):
            before_trim = memory()['Rss']
            value = trim(pad)
            trim_samples.append((before_trim, memory()['Rss']))
            return value

        app.heap_trim.trim = observed_trim
        capture_before = rail.captures
        app.finger = True
        stop = []
        hero.cache_worker = SimpleNamespace(poll=lambda: 0 if stop else None, terminate=lambda: stop.append(True))
        publish()
        until(lambda: app.ui_priority.mode == 'print')
        assert not app.printmode.speculative and not app.printmode.lean
        assert not files.allow_read_ahead and cache.bytes and len(rail.entries) == 5
        assert stop, 'Visible tint worker was not stopped on print entry'
        # A synthetic in-flight compositor represents the production ownership boundary.
        rail.transition = object()
        app.finger = False
        run(.3)
        assert not app.printmode.lean and len(rail.entries) == 5 and app.view == ('browse', 'home')
        rail.transition = None
        safe_at = time.monotonic()
        until(lambda: app.printmode.lean and not app.printmode.shed_pending)
        until(lambda: not files.ready)
        shed_seconds = time.monotonic() - safe_at
        assert not cache.bytes and len(rail.entries) == 1
        until(lambda: app.heap_trim.last_trim >= safe_at, 5)
        trim_seconds = time.monotonic() - safe_at
        app.heap_trim.trim = trim
        after = memory()
        frame = hero.frame
        run(.6)
        assert hero.frame == frame and not hero.timer and hero.cache_worker is None
        assert rail.captures == capture_before
        entry, = rail.entries.values()
        previous = SimpleNamespace(key=next(key for key in rail.keys if key != entry.screen.key))
        # Use the real RailSnapshots.start branch over a simulated scanout.
        def deny_effect(*args):
            raise AssertionError('Lean started an effect')

        with override(RailSnapshots, 'start_neon', deny_effect):
            assert rail.start(previous, entry) and counters['cuts'] == 1 and rail.transition is None
        assert shed_seconds <= 2
        emit(phase='lean', nice=app.ui_priority.level, rss_before_kib=before['Rss'], rss_after_kib=after['Rss'],
             pss_before_kib=before['Pss'], pss_after_kib=after['Pss'],
             shed_seconds=shed_seconds, hero_frame=frame, hero_timer=False, capture_delta=0,
             prefetch=False, cuts=counters['cuts'], rail_entries=len(rail.entries))
        from kms_display import SIZE

        emit(phase='shed_buckets', snapshots_bytes=(snapshots_before - len(rail.entries)) * SIZE,
             preview_bytes=preview_bytes, thumbnails_bytes=thumbs_bytes, tint_worker_stopped=bool(stop),
             tint_worker_rss_measured=False, anonymous_pss_kib=[before['Pss_Anon'], after['Pss_Anon']],
             python_allocator_blocks=[blocks_before, sys.getallocatedblocks()],
             trim_rss_kib=trim_samples, trim_seconds=trim_seconds)
        test_lean_drags(app, ui, hero)

    publish()
    until(lambda: app.view[0] == 'print' and app.pstate() == 'printing')
    run(2)
    counters.clear()
    updates.clear()
    samples = []
    begin = time.monotonic()
    for _ in range(24):
        t, cpu = time.monotonic(), time.process_time()
        run(1)
        samples.append(100 * (time.process_time() - cpu) / (time.monotonic() - t))
    duration = time.monotonic() - begin
    interval = min(b - a for a, b in zip(updates, updates[1:]))
    if not baseline:
        assert app.printmode.lean and not app.printmode.speculative
        assert interval >= .495, (interval, updates)
        assert app.snapshots.captures == capture_before and not counters['hidden']
        assert not app.files_thumbs.ready and not app.files_thumbs.allow_read_ahead
    else:
        assert not app.printmode.lean and app.printmode.speculative
    assert app.ui_priority.level == 10
    from statistics import median

    emit(phase='steady', baseline=baseline, duration=duration, latest_progress=app.progress(),
         nice=app.ui_priority.level,
         updates=len(updates), update_hz=len(updates) / duration, min_update_interval=interval,
         pixels_per_second=counters['pixels'] / duration,
         cpu_median=median(samples), cpu_p95=sorted(samples)[math.ceil(.95 * len(samples)) - 1],
         cpu_samples=samples)

    if not baseline:
        publish(**IDLE)
        until(lambda: app.printmode.idle_since is not None)
        run(9.5)
        assert app.printmode.lean and app.ui_priority.level == 10
        until(lambda: not app.printmode.lean, 2)
        idle_seconds = time.monotonic() - app.printmode.idle_since
        assert 10 <= idle_seconds < 10.5 and app.ui_priority.level == 0
        emit(phase='recovery', idle_seconds=idle_seconds, nice=app.ui_priority.level)

        for event in ('notify_filelist_changed', 'notify_klippy_ready'):
            before = time.monotonic()
            publish(event=event, **IDLE)
            until(lambda: app.printmode.memory_event_at >= before and not app.printmode.shed_pending)
            assert app.printmode.lean_requested() and not files.allow_read_ahead
            assert not app.printmode.lean and app.ui_priority.level == 0
            emit(phase='memory_event', event=event, shed_seconds=time.monotonic() - before,
                 animation_mode='rich', nice=app.ui_priority.level)
        publish(down=True, **IDLE)
        until(lambda: app.st().get('stale') or not app.moon.state.get('online'))
        before = time.monotonic()
        publish(**IDLE)
        until(lambda: app.printmode.memory_event_at >= before and app.moon.state.get('online')
              and not app.moon.state.get('stale') and not app.printmode.shed_pending)
        assert app.printmode.lean_requested() and app.printmode.lean and app.ui_priority.level == 10
        emit(phase='memory_event', event='moonraker_reconnect', shed_seconds=time.monotonic() - before,
             animation_mode='lean due to prior stale telemetry', nice=app.ui_priority.level)


def replay(baseline):
    os.environ.update(KOBRA_FAKE_REAL='http://127.0.0.1:1', KOBRA_FAKE_CONFIG=str(ROOT / 'fixture.json'),
                      KOBRA_MOONRAKER=f'http://{ADDRESS}:{PORT}', KOBRA_LVGL_STOCK='1',
                      KOBRA_PRINTMODE='0' if baseline else '1', UI_NICE='10',
                      KOBRA_HERO_TINT_WORKER='0', KOBRA_CACHE=str(ROOT / 'cache'))
    for flag in ('KOBRA_DEMO', 'KOBRA_DYNAMIC_NICE', 'KOBRA_BOOT_STAGE'):
        os.environ.pop(flag, None)
    publish(**IDLE)
    server = subprocess.Popen([sys.executable, '-I', '-B', __file__, 'serve'])
    try:
        for _ in range(100):
            try:
                with urlopen(os.environ['KOBRA_MOONRAKER'] + '/moonclient-ready', timeout=.25):
                    break
            except OSError:
                time.sleep(.05)
        else:
            raise AssertionError('Loopback fake Moonraker did not start')
        run_app(baseline)
    finally:
        server.terminate()
        server.wait(5)


def run_app(baseline):
    from nice_host_display import use_headless_display

    with override(logging.handlers, 'RotatingFileHandler', lambda *args, **kwargs: logging.StreamHandler()):
        import main as ui
    import instant_nav
    import kms_display
    import moon
    import thumb_cache as thumbnail
    import ui_transition

    ui.App.backlight = ui.App.keep_stock_paused = lambda *args: None
    ui.App.reset_touch_axes = staticmethod(lambda: None)
    ui.available_kib = thumbnail.available_kib = lambda: 90 * 1024
    moon.GCODES = str(ROOT / 'gcodes')
    moon.CACHE = str(ROOT / 'cache')
    moon.Moon._read_net = lambda _: None
    counters = Counter()
    updates = []

    def labels(app):
        if app.view and app.view[0] == 'print':
            updates.append(time.monotonic())
        return refresh(app)

    def hidden(app, now):
        counters['hidden'] += 1
        return refresh_hidden(app, now)

    def render(_renderer, root, scratch, pixels):
        memset(int(ui.lv.ffi.cast('uintptr_t', pixels)), 0, kms_display.SIZE)

    refresh, refresh_hidden = ui.App.refresh_labels, ui.App.refresh_hidden
    ui.App.refresh_labels, ui.App.refresh_hidden = labels, hidden
    ui_transition.__file__ = str(ROOT / 'tools/ui_transition.py')
    instant_nav.SnapshotRenderer.__init__ = lambda *_: None
    instant_nav.SnapshotRenderer.render = render
    use_headless_display(ui, lambda pixels: counters.update(pixels=pixels))
    app = ui.App()
    if not baseline:
        model_scanout(app, ui.lv, counters)
    exercise(app, ui, thumbnail, counters, updates, baseline)


if __name__ == '__main__':
    if sys.argv[1] == 'serve':
        serve()
    elif sys.argv[1] == 'policy':
        policy_table()
    else:
        replay(baseline=sys.argv[1] == 'baseline')
