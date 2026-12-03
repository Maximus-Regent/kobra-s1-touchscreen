"""Headless L8 view, retained navigation and software-backed snapshot checks."""
import json
from hashlib import sha256
from io import BytesIO
import logging.handlers
import os
from pathlib import Path
from statistics import median, quantiles
import sys
from time import perf_counter_ns
import time
from types import SimpleNamespace
from unittest.mock import patch

import lvgl as lv
from PIL import Image

with patch.object(logging.handlers, 'RotatingFileHandler', return_value=logging.StreamHandler()):
    import main as ui

from instant_nav import RailSnapshots

FULL = (0, 0, 799, 479)  # L8 before the freshness delta


def make_panel_probes(frames, candidate, out):
    """Use stable body/action pixels that discriminate the destination from its source."""
    def pixel(frame, x, y):
        i = (800 * y + x) * 4
        return frame[i:i + 3]

    def stable(frame, x, y):
        expected = pixel(frame, x, y)
        return all(pixel(frame, xx, yy) == expected for xx, yy in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))

    def group(before, after, rect, last=False, flat=True):
        x0, y0, x1, y1 = rect
        positions = range(y1 - 1, y0, -5) if last else range(y0, y1, 1 if y1 - y0 < 10 else 5)
        coordinates = [(x, y) for y in positions for x in range(x0, x1, 11)
                       if (not flat or stable(after, x, y)) and pixel(before, x, y) != pixel(after, x, y)]
        assert coordinates, rect
        pick = coordinates[:4] if last else coordinates[::max(1, len(coordinates) // 4)][:4]
        return [[x, y, pixel(after, x, y).hex()] for x, y in pick]

    destinations = {'home': 45, 'files': 205, 'fil1': 125, 'fil2': 125, 'blue': 125}
    gates = {name: [[88, y, pixel(frames[name], 88, y).hex()]] for name, y in destinations.items() if name in frames}
    body = (143, 116, 442, 333) if candidate else (133, 100, 776, 287)
    routes = {source: {'body': group(frames[source], frames['fil1'], body),
                       'actions': group(frames[source], frames['fil1'], (134, 406, 775, 456), last=True)}
              for source in ('home', 'files')}
    slots = {}
    for source, target in (('fil1', 'fil2'), ('fil2', 'fil1')):
        slot = 1 if target == 'fil2' else 0
        if candidate:
            ring = (490, 69 + 72 * slot, 784, 73 + 72 * slot)
        else:
            ring = (123 + 167 * slot, 63, 273 + 167 * slot, 68)
        groups = {'ring': group(frames[source], frames[target], ring)}
        if candidate:
            groups['led'] = group(frames[source], frames[target], (165, 226, 290, 270), flat=False)
        slots[target] = groups
    proof = None
    if candidate:
        def ace_rgb(frame):
            return b''.join(b''.join(pixel(frame, x, y) for x in range(104, 472)) for y in range(72, 352))
        proof = {'old': sha256(ace_rgb(frames['fil1'])).hexdigest(), 'blue': sha256(ace_rgb(frames['blue'])).hexdigest(),
                 'probes': group(frames['fil1'], frames['blue'], (160, 130, 225, 235), flat=False)}
    name = 'candidate' if candidate else 'base'
    groups = [*gates.values(), *(p for route in routes.values() for p in route.values()),
              *(p for slot in slots.values() for p in slot.values())]
    if proof:
        groups.append(proof['probes'])
    coordinates = sorted({(x, y) for points in groups for x, y, _ in points})
    dry_pixels = {scene: {f'{x},{y}': pixel(frame, x, y).hex() for x, y in coordinates}
                  for scene, frame in frames.items()}
    result = dict(gates=gates, routes=routes, slots=slots, proof=proof, dry_pixels=dry_pixels,
                  fresh_delta=hasattr(ui.App, 'snapshot_stamp'))
    (out / f'{name}-probes.json').write_text(json.dumps(result, indent=2))


class Clock:
    now = time.monotonic()

    def monotonic(self):
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


class FakeMoon:
    priority_busy = False
    priority_until = 0.0

    def __init__(self, **_):
        self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'},
                      'mmu': {'num_gates': 4, 'gate': -1, 'gate_color': ['f2f2ee', '9ea6b4', '212721', '000000'],
                              'gate_material': ['PETG', 'PLA', 'PLA', '?'], 'gate_status': [1, 1, 1, 0]}}
        self.last_online = self.state
        self.files = self.history = []
        self.files_ready = True
        self.files_ver = self.meta_ver = 0
        self.net, self.busy = {}, {}
        self.notice = self.offline_since = None
        self.light = False
        self.cache_dir = os.environ['KOBRA_CACHE']

    def set_colour(self, slot, value):
        mmu = dict(self.state['mmu'])
        colors = list(mmu['gate_color'])
        colors[slot] = value
        mmu['gate_color'] = colors
        self.state = {**self.state, 'mmu': mmu}

    def noop(self, *_args, **_kw):
        pass

    set_touching = set_view = start_background = prefetch_file_metadata = file_metadata = meta = send = noop


class Page:
    def __init__(self):
        self.pixels = lv.ffi.new('uint8_t[]', 800 * 480 * 4)

    def sync(self, **_):
        pass


class Backend:
    busy = False
    allocate_snapshot = staticmethod(Page)

    def snapshot_writable(self, _):
        return True

    def present_snapshot(self, page):
        self.presented = bytes(lv.ffi.buffer(page.pixels))
        return True


def stats(times):
    return {'n': len(times), 'median_ms': median(times), 'p95_ms': quantiles(times, n=20)[18]}


def run(arm, out):
    key = ui.BROWSE_VIEWS['filament']
    clock = Clock()
    ui.time = clock
    ui.Moon = FakeMoon
    ui.ICONS = os.environ['HOST_ICONS']
    ignored = lambda *args: None
    ui.App.reset_touch_axes = ui.App.keep_stock_paused = ui.App.backlight = ignored
    ui.App.create_display_pipeline = ignored
    lv.display.set_rotation = lv.linux_fbdev_set_file = ignored
    pixels = lv.ffi.new('uint8_t[]', 800 * 480 * 4)
    C, ffi = lv._lvgl, lv.ffi
    feedback = []
    trace_frames = False
    probe_frame = None
    slot_trace = os.environ.get('KOBRA_SLOT_TRACE') == '1'
    led_delta = os.environ.get('KOBRA_LED_DELTA') == '1'

    @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(display, _area, _pixels):
        # The KMS pipeline queues a page at the last damage flush of the frame.
        if (trace_frames or probe_frame is not None) and C.lv_display_flush_is_last(display):
            frame = bytes(ffi.buffer(pixels))
            if trace_frames:
                feedback.append(frame)
            if probe_frame is not None:
                probe_frame(frame)
        C.lv_display_flush_ready(display)

    def create_display():
        display = lv.display_create(800, 480)
        display.set_color_format(lv.COLOR_FORMAT.XRGB8888)
        display.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
        display.set_flush_cb(flush)
        return display

    pointer = [0, 0, 0]

    @ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
    def read_pointer(_device, report):
        report.point.x, report.point.y, report.state = pointer

    def create_pointer(app):
        indev = lv.indev_create()
        indev.set_display(app.disp)
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_read_cb(read_pointer)
        indev.get_read_timer().set_period(8)
        return SimpleNamespace(indev=indev, reports=SimpleNamespace(queue=[]))

    lv.linux_fbdev_create = create_display
    if slot_trace:
        # Replay the panel injector through L8's real nonblocking evdev reader.
        # Convert to logical coordinates here because this host display isn't rotated.
        import ui_motion
        from queued_pointer import QueuedPointer
        from rp import touch

        ui_motion.time = clock
        rx, tx = os.pipe2(os.O_NONBLOCK)

        def create_evdev(app):
            evdev = QueuedPointer(lv, app.disp, 800, 480, app.wake_on_press, path=f'/proc/self/fd/{rx}', grab=False)

            @ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
            def read_logical(indev, data):
                evdev.read_cb(indev, data)
                data.point.x, data.point.y = 799 - data.point.x, 479 - data.point.y

            evdev.indev.set_read_cb(read_logical)
            evdev.read_logical = read_logical
            return evdev

        ui.App.create_pointer = create_evdev
    else:
        ui.App.create_pointer = create_pointer
    errors = []
    sys.unraisablehook = lambda error: errors.append(repr(error.exc_value))
    app = ui.App()
    app.update_timer.pause()
    assert app.view == ('browse', 'home') and app.first_frame_rendered

    def inject(x, y, down):
        if slot_trace:
            wire = BytesIO()
            touch(wire, x, y, down, 1001)
            os.write(tx, wire.getvalue())
            app.touch.read()
        else:
            pointer[:] = (x, y, int(down))

    def advance(ms):
        for _ in range(ms // 4):
            clock.now += .004
            lv.tick_inc(4)
            lv.timer_handler()

    def hidden():
        app.hidden_cursor = tuple(app.screens).index(key) if key in app.screens else 0
        app._state = app.moon.state
        try:
            start = perf_counter_ns()
            app.refresh_hidden(clock.now)
            return (perf_counter_ns() - start) / 1e6
        finally:
            app._state = None

    def rss():
        for line in Path('/proc/self/smaps_rollup').read_text().splitlines():
            if line.startswith('Rss:'):
                return int(line.split()[1])
        raise RuntimeError('no host RSS sample')

    def ace_roi(fb):
        return b''.join(fb[y * 3200 + 416:y * 3200 + 1888] for y in range(72, 352))

    app.prebuild_views = [key]
    app.prebuild_at = clock.now
    app.last_touch = clock.now - 3
    rss_before = rss()
    cold = hidden()
    rss_after = rss()
    screen = app.screens[key]
    warm = []
    for i in range(24):
        app.moon.set_colour(1, '9ea6b4' if i % 2 else '0086d6')
        warm.append(hidden())
        advance(8)
    assert app.screens[key] is screen and app.view == ('browse', 'home')
    calls = []
    original_refresh = app.refresh_parts

    def refresh():
        start = perf_counter_ns()
        changed = original_refresh()
        if app.current is screen:
            calls.append((perf_counter_ns() - start) / 1e6)
        return changed

    app.refresh_parts = refresh
    attach = {}
    for origin in ('home', 'files'):
        samples = []
        for _ in range(24):
            app.nav(origin)
            advance(8)
            start = perf_counter_ns()
            app.nav('filament')
            lv.refr_now(app.disp)
            samples.append((perf_counter_ns() - start) / 1e6)
            assert app.current is screen
            advance(8)
        attach[origin] = stats(samples)

    selections, press_paths = [], []
    paired_flushes = 0
    for i in range(24):
        slot = 1 if i % 2 == 0 else 0
        if arm == 'candidate':
            x, y = (610, 174) if slot == 1 else (190, 218)
        else:
            x, y = (364, 153) if slot == 1 else (190, 153)
        inject(x, y, True)
        advance(24)
        before_release = ace_roi(bytes(ffi.buffer(pixels))) if arm == 'candidate' else None
        calls.clear()
        trace_frames = True
        feedback.clear()
        inject(x, y, False)
        advance(40)
        trace_frames = False
        assert app.sel_slot == slot and app.current is screen and calls, (slot, app.sel_slot, calls, errors)
        if arm == 'candidate':
            offset = ((70 + 72 * slot) * 800 + 620) * 4
            ring_frame = next(i for i, frame in enumerate(feedback) if frame[offset:offset + 3] == b'\xff\xff\xff')
            led_frame = next(i for i, frame in enumerate(feedback) if ace_roi(frame) != before_release)
            if led_delta:
                assert ring_frame == led_frame, (ring_frame, led_frame)
                paired_flushes += 1
            else:
                assert ring_frame < led_frame, (ring_frame, led_frame)
        selections.extend(calls)
        press_paths.append(len(feedback))

    for tab, y in (('home', 42), ('filament', 122), ('files', 202), ('filament', 122)):
        inject(50, y, True)
        advance(24)
        inject(50, y, False)
        advance(40)
        assert app.view == ('browse', tab), (tab, app.view, errors)

    proof = None
    lv.refr_now(app.disp)
    if arm == 'candidate':
        Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(pixels)), 'raw', 'BGRX').save(out / 'filament.png')
    app.nav('home')
    backend = Backend()
    app.display_pipeline = SimpleNamespace(scanout=backend, snapshot_scratch=Page().pixels, resume_flushes=ignored,
                                           retry=ignored, retry_deadline=None)
    snapshots = app.snapshots = RailSnapshots(lv, app.disp, app.display_pipeline, Path(ui.HERE), [key], ui.widget_event)
    fixed = hasattr(app, 'snapshot_stamp')

    def capture():
        app._state = app.moon.state
        try:
            extra = (app.snapshot_stamp,) if fixed else ()
            snapshots.capture_one(app.screens, clock.now, app.prepare_snapshot, *extra)
        finally:
            app._state = None

    capture()
    deferred_guard = None
    if arm == 'candidate' and slot_trace:
        from ace_widget import AceWidget

        app.nav('filament')
        advance(40)
        ui.settle_presses()
        lv.refr_now(app.disp)
        capture()
        before_ace = ace_roi(bytes(ffi.buffer(pixels)))
        target_slot = 1
        assert app.sel_slot == 0
        ring = ((70 + 72 * target_slot) * 800 + 620) * 4
        origin, begin = clock.now, perf_counter_ns()
        events = []

        def mark(name, **detail):
            events.append(dict(event=name, host_ms=round((perf_counter_ns() - begin) / 1e6, 3),
                               lvgl_ms=round((clock.now - origin) * 1000, 3), **detail))

        frame_state = (False, False)

        def record_frame(frame):
            nonlocal frame_state
            visible = frame[ring:ring + 3] == b'\xff\xff\xff', ace_roi(frame) != before_ace
            if visible != frame_state:
                mark('flush', ring=visible[0], led=visible[1])
                frame_state = visible

        actual_render = snapshots.renderer.render
        actual_compose = AceWidget._compose
        actual_hidden = app.refresh_hidden

        def render_snapshot(*args):
            mark('capture-start', idle_ms=round((clock.now - app.last_touch) * 1000))
            result = actual_render(*args)
            mark('capture-end')
            return result

        def compose(widget, *args):
            mark('compose-start', slot=args[1])
            result = actual_compose(widget, *args)
            mark('compose-end', rect=result)
            return result

        def refresh_hidden(now):
            if not any(event['event'] == 'refresh-hidden' for event in events):
                mark('refresh-hidden', idle_ms=round((now - app.last_touch) * 1000))
            return actual_hidden(now)

        probe_frame = record_frame
        with (patch.object(snapshots.renderer, 'render', render_snapshot),
              patch.object(AceWidget, '_compose', compose),
              patch.object(app, 'refresh_hidden', refresh_hidden)):
            last_touch = app.last_touch
            advance(40)
            inject(610, 174, True)
            mark('touch-down', last_touch_updated=app.last_touch > last_touch)
            down_touch = app.last_touch
            advance(56)
            mark('release-injected')
            inject(610, 174, False)
            assert app.last_touch > down_touch and app.sel_slot == target_slot
            mark('touch-up', last_touch_updated=True)
            app.update_timer.resume()
            for step in range(30):
                app.update_timer.ready()
                if step == 0:
                    mark('snapshot-advance', transition=snapshots.transition is not None)
                snapshots.advance()
                advance(100)
            app.update_timer.pause()
        probe_frame = None
        flushes = [e for e in events if e['event'] == 'flush']
        if led_delta:
            assert flushes[0]['ring'] and flushes[0]['led']
        else:
            assert flushes[0]['ring'] and not flushes[0]['led'] and flushes[1]['led']
        (out / 'slot-trace.json').write_text(json.dumps(events, indent=2))
        captured = next(e for e in events if e['event'] == 'capture-start')
        assert captured['idle_ms'] >= 2000 and captured['lvgl_ms'] > flushes[-1]['lvgl_ms'], events

        if led_delta and hasattr(snapshots, 'view_busy'):
            original = app.moon.state
            colours = dict(original['mmu'], gate_color=['f2f2ee', 'e53935', '212721', '000000'])
            occupied = dict(colours, gate_status=[1, 1, 1, 1])
            deferred_guard = {}
            for kind, mmu in (('colour', colours), ('occupancy', occupied)):
                app.moon.state = dict(original, mmu=mmu)
                app.render()
                assert snapshots.view_busy(screen)
                before = snapshots.captures
                capture()
                assert snapshots.captures == before
                advance(40)
                assert not snapshots.view_busy(screen)
                capture()
                assert snapshots.captures == before + 1
                deferred_guard[kind] = {'captures_while_pending': 0, 'captures_after_present': 1}
            app.moon.state = original

        app.moon.set_colour(1, '9ea6b4')
        app.sel_slot = 0
        app.nav('home')
        hidden()
        capture()
    if arm == 'candidate':
        entry = snapshots.entries[key]
        old_page = bytes(ffi.buffer(entry.page.pixels))
        app.moon.set_colour(0, '0086d6')  # same state publication contract as the fake Moonraker poll
        hidden()
        if fixed:
            assert screen.snapshot_revision != entry.revision
        else:
            assert FULL in entry.damage, entry.damage
        capture()
        assert (entry.revision == screen.snapshot_revision and not entry.dirty) if fixed else not entry.damage
        assert bytes(ffi.buffer(entry.page.pixels)) != old_page, 'retained page did not change'
        snapshots.keys = ('browse', 'home'), ('browse', 'files'), key
        app.nav('filament', rail=True)
        app.render()
        assert snapshots.hits == 1, (app.view, app.rail_target, entry)
        assert backend.presented != old_page
        lv.refr_now(app.disp)
        latest = Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(pixels)), 'raw', 'BGRX')
        first = Image.frombytes('RGB', (800, 480), backend.presented, 'raw', 'BGRX').rotate(180)
        rect = (104, 72, 472, 352)
        assert first.crop(rect).tobytes() == latest.crop(rect).tobytes()
        first.save(out / 'hidden-colour-first-snapshot.png')
        proof = 'Hidden refresh, recapture, then first submitted snapshot equals the live ACE crop.'
    else:
        snapshots.keys = ('browse', 'home'), ('browse', 'files'), key
    snapshot_attach = {}
    for origin in ('home', 'files'):
        samples = []
        for _ in range(24):
            app.nav(origin)
            advance(8)
            old_keys = snapshots.keys
            snapshots.keys = [key]
            capture()  # time a warmed cached submission, not the idle recapture
            snapshots.keys = old_keys
            hits = snapshots.hits
            start = perf_counter_ns()
            app.nav('filament', rail=True)
            app.render()
            samples.append((perf_counter_ns() - start) / 1e6)
            assert snapshots.hits == hits + 1
            advance(8)
        snapshot_attach[origin] = stats(samples)
    unpublished_race = None
    if arm == 'candidate':
        app.nav('home')
        app.moon.set_colour(0, 'e53935')
        app.nav('filament', rail=True)
        hits_before = snapshots.hits
        feedback.clear()
        trace_frames = True
        app.render()  # bypass the scheduled hidden refresh, as an immediate tap can do
        lv.refr_now(app.disp)
        advance(40)
        lv.refr_now(app.disp)
        trace_frames = False
        current = Image.frombytes('RGB', (800, 480), bytes(ffi.buffer(pixels)), 'raw', 'BGRX')
        if fixed:
            assert snapshots.hits == hits_before and feedback, 'freshness check accepted the stale page'
            first = Image.frombytes('RGB', (800, 480), feedback[0], 'raw', 'BGRX')
            unpublished_race = first.crop(rect).tobytes() != current.crop(rect).tobytes()
            assert not unpublished_race
            first.save(out / 'immediate-tap-first-repaint.png')
        else:
            first = Image.frombytes('RGB', (800, 480), backend.presented, 'raw', 'BGRX').rotate(180)
            unpublished_race = first.crop(rect).tobytes() != current.crop(rect).tobytes()
            assert unpublished_race, 'expected the unchanged L8 candidate-before-refresh ordering'
    assert not errors, errors
    if os.environ.get('KOBRA_PANEL_REFERENCES') == '1':
        app.snapshots = app.display_pipeline = None
        frames = {}
        app.moon.set_colour(0, 'f2f2ee')
        for name, tab, slot in (('home', 'home', 0), ('files', 'files', 0), ('fil1', 'filament', 0),
                                ('fil2', 'filament', 1), ('blue', 'filament', 0)):
            if name == 'blue':
                if arm == 'base':
                    break
                app.moon.set_colour(0, '0086d6')
            app.sel_slot = slot
            app.nav(tab)
            advance(40)
            ui.settle_presses()
            lv.refr_now(app.disp)
            frames[name] = bytes(ffi.buffer(pixels))
        make_panel_probes(frames, arm == 'candidate', out)
    print(json.dumps({'arm': arm, 'cold_prebuild_ms': cold, 'warm_hidden': stats(warm), 'attach': attach,
                      'snapshot_submit': snapshot_attach, 'rss_kib': [rss_before, rss_after],
                      'select_refresh': stats(selections), 'ring_before_led': arm == 'candidate' and not led_delta,
                      'paired_selection_flushes': paired_flushes, 'deferred_snapshot_guard': deferred_guard,
                      'min_complete_frames_per_tap': min(press_paths), 'snapshot': proof,
                      'stale_snapshot_before_hidden_refresh': unpublished_race}, indent=2))


if __name__ == '__main__':
    run(sys.argv[1], Path(sys.argv[2]))
