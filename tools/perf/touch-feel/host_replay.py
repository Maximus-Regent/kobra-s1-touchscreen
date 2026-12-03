"""Deterministic app replay with the native WSL LVGL binding and a fake catalog."""
import logging
import logging.handlers
import math
import mmap
import os
from statistics import median
import sys
import tempfile
import time
from types import SimpleNamespace

import lvgl as lv
import fbdev_180
import kms_display
import ui_motion
from traces import traces
from queued_pointer import INPUT_EVENT, QueuedPointer

handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda *args, **kwargs: logging.StreamHandler()
try:
    import main as ui
finally:
    logging.handlers.RotatingFileHandler = handler


class Clock:
    ms = 100_000

    def monotonic(self):
        return self.ms / 1000

    def monotonic_ns(self):
        return self.ms * 1_000_000

    def __getattr__(self, attr):
        return getattr(time, attr)


class FakeMoon:
    state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'}}
    files = [{'path': f'{n}.gcode', 'modified': n} for n in range(12)]
    history = []
    light = False
    files_ver = meta_ver = 0
    notice = offline_since = None
    net = {}
    busy = {}
    commands = []

    def meta(self, path):
        return {}

    def set_touching(self, touching):
        pass

    def refresh_files_on_open(self):
        pass

    def send(self, kind, **fields):
        self.commands.append((kind, fields))


def ignore(*args):
    pass


clock = Clock()
ui.time = ui_motion.time = clock
ui.Moon = FakeMoon
ui.font = lambda *_: lv.font_get_default()
ui.App.backlight = ui.App.keep_stock_paused = ui.App.reset_touch_axes = ignore
lv.linux_fbdev_set_file = lv.evdev_grab_device = lv.evdev_set_calibration = ignore
pixels = lv.ffi.new('uint8_t[]', 800 * 480 * 4)
read_fd, write_fd = os.pipe()
pressed = False
tracking = 0
audit = None


class DisplayDevice:
    """Emulate the DRM ioctl boundary while using the real KMS page writer."""
    def __init__(self):
        self.fd = os.open(os.devnull, os.O_RDONLY)
        self.buffers = []
        self.queued = self.shown = None
        self.library = SimpleNamespace(drmModeRmFB=ignore)

    def create_buffer(self):
        index = len(self.buffers)
        buffer = mmap.mmap(-1, kms_display.SIZE)
        self.buffers.append(buffer)
        return index, index + 1, kms_display.STRIDE, buffer

    def remember_console(self):
        pass

    def restore(self):
        pass

    def queue(self, page):
        if audit is not None and 'queued' not in audit:
            audit['queued'] = time.thread_time_ns()
            offset = audit['pixel_offset']
            audit['first_pixel'] = int.from_bytes(self.buffers[page][offset:offset + 3], 'little')
        self.queued = page
        self.flip_deadline = time.monotonic() + 2

    def wait(self):
        self.shown = self.queued
        return clock.monotonic_ns()


class FramebufferAttributes:
    def __truediv__(self, name):
        value = {'virtual_size': '800,480', 'stride': '3200', 'pan': '0,0'}[name]
        return SimpleNamespace(read_text=lambda: value)


backing = tempfile.TemporaryFile()
backing.truncate(kms_display.SIZE)
fbdev_180.Path = lambda _: FramebufferAttributes()
fbdev_180.open = lambda *_a, **_kw: os.fdopen(os.dup(backing.fileno()), 'r+b')
kms_display.Display = DisplayDevice
kms_display.available_kib = lambda: 100 * 1024


@lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(disp, _area, _pixels):
    lv._lvgl.lv_display_flush_ready(disp)


def display():
    disp = lv.display_create(800, 480)
    disp.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    disp.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.DIRECT)
    disp.set_flush_cb(flush)
    disp.get_refr_timer().set_period(ui_motion.FRAME_MS)
    return disp


def pointer(app):
    return QueuedPointer(lv, app.disp, 800, 480, app.wake_on_press,
                         path=f'/proc/self/fd/{read_fd}', grab=False)


def advance(ms):
    while ms > 0:
        step = min(ms, 8)
        clock.ms += step
        lv.tick_inc(step)
        lv.timer_handler()
        ms -= step


def touch(x, y, down, *, at=None):
    global pressed, tracking
    records = [(3, 0x2f, 0)]
    if down != pressed:
        tracking += int(down)
        records.append((3, 0x39, tracking if down else -1))
    records += [(3, 0x35, 800 - x), (3, 0x36, 480 - y)]
    if down != pressed:
        records.append((1, 0x14a, int(down)))
    records.append((0, 0, 0))
    seconds, millis = divmod(clock.ms if at is None else at, 1000)
    data = b''.join(INPUT_EVENT.pack(seconds, millis * 1000, *record) for record in records)
    assert os.write(write_fd, data) == len(data)
    pressed = down
    if at is None:
        if audit is not None:
            audit['read'] = time.thread_time_ns()
        app.touch.read()
        lv.timer_handler()


def rotated_offset(x, y):
    return (800 * (479 - y) + 799 - x) * 4


def pixel(x, y):
    app.display_pipeline.present()
    device = app.display_pipeline.scanout._device
    i = rotated_offset(x, y)
    return int.from_bytes(device.buffers[device.shown][i:i + 3], 'little')


lv.linux_fbdev_create = display
ui.App.create_pointer = pointer
errors = []
sys.unraisablehook = lambda error: errors.append(error.exc_value)
app = ui.App()
assert app.display_pipeline.mode == 'KMS page flip'
advance(40)
clicks = []
app.open_start = clicks.append
app.nav('files')
advance(40)
assert app.view == ('browse', 'files'), app.view


def measure_press_path():
    global audit
    probe = ui.box(lv.layer_top(), 405, 14, 100, 48, bg=ui.S)
    ui.tap(probe, ignore, ui.S2)
    original = ui.show_press

    def record_press(obj):
        if audit is not None:
            audit['pressed'] = time.thread_time_ns()
        original(obj)

    ui.show_press = record_press

    def summary(samples):
        ordered = sorted(samples)
        return f'{median(ordered):.1f}/{ordered[math.ceil(.95 * len(ordered)) - 1]:.1f}'

    for label, (x, y), sample_px in (('toolbar probe', (454, 38), (454, 38)),
                                     ('Files tile', (208, 196), (157, 246))):
        pre_press = []
        to_queue = []
        for i in range(124):
            advance(160)
            assert pixel(*sample_px) != ui.S2, label
            audit = {'pixel_offset': rotated_offset(*sample_px)}
            touch(x, y, True)
            seen = audit
            audit = None
            assert seen['read'] <= seen['pressed'] <= seen['queued'], (label, seen)
            assert seen['first_pixel'] == ui.S2, (label, seen)
            assert pixel(*sample_px) == ui.S2, label
            advance(130)
            touch(x, y, False)
            if i >= 4:
                pre_press.append((seen['pressed'] - seen['read']) / 1000)
                to_queue.append((seen['queued'] - seen['read']) / 1000)
        print(f'{label}: thread CPU µs p50/p95, read→press {summary(pre_press)}, '
              f'read→KMS queue {summary(to_queue)}')
    assert not errors, errors
    app.display_pipeline.close()
    app.pointer.close()


if '--press-cost' in sys.argv:
    measure_press_path()
    sys.exit()

candidate = '--base' not in sys.argv
if candidate:
    rest = pixel(157, 246)
    touch(208, 196, True)
    assert pixel(157, 246) == ui.S2 and rest != ui.S2, 'down must paint before release'
    touch(206, 116, True)
    assert not ui.PRESSED_FILLS, 'slide-off must clear the press'
    touch(208, 196, False)
    advance(320)
    assert not clicks and pixel(157, 246) == rest
    touch(125, 220, True)
    assert ui.PRESSED_FILLS
    touch(118, 220, True)
    assert not ui.PRESSED_FILLS, 'leaving the hit area within slop still cancels press feedback'
    touch(125, 220, False)
    advance(300)
    assert not clicks

    confirms = []
    hold = ui.box(lv.layer_top(), 460, 8, 136, 68, bg=ui.S)
    ui.hold(hold, lambda: confirms.append(clock.ms), 136, 68)
    advance(24)
    touch(502, 45, True)
    advance(985)
    touch(502, 45, False)
    advance(80)
    assert not confirms, 'release before one second must cancel'
    touch(502, 45, True)
    advance(350)
    touch(517, 45, True)
    advance(800)
    touch(502, 45, False)
    advance(80)
    assert not confirms, 'drag slop must disarm a hold'
    touch(502, 45, True)
    advance(1020)
    assert len(confirms) == 1
    advance(320)
    touch(502, 45, False)
    advance(80)
    assert len(confirms) == 1, 'confirmed hold must fire exactly once'
    hold.delete()

    def drag_right_from(page):
        app.files_page = page
        app.render()
        advance(40)
        touch(208, 196, True)
        advance(20)
        touch(290, 196, True)
        advance(24)
        offset = app.current.files_drag_x
        touch(290, 196, False)
        advance(300)
        assert app.files_page == 0 and app.current.files_drag_x == 0
        return offset

    edge = drag_right_from(0)
    interior = drag_right_from(1)
    assert 0 < edge < interior, (edge, interior)

    # Batch the entire fling in one read. The report timestamps still encode
    # the gesture's motion even when dispatch happens in a single app tick.
    fling = next(trace for trace in traces() if trace.name == 'short forward fling')
    for ms, x, y in fling.samples:
        touch(x, y, True, at=clock.ms + ms)
    touch(x, y, False, at=clock.ms + fling.release_ms)
    app.touch.read()
    advance(320)
    assert app.files_page == fling.target and not clicks

    touch(208, 196, True)
    advance(20)
    touch(288, 196, True)
    advance(20)
    assert app.current.files_drag_x != 0
    marker = [(0, 3, 0), (0, 0, 0)]  # SYN_DROPPED and its terminating SYN_REPORT.
    assert os.write(write_fd, b''.join(INPUT_EVENT.pack(0, 0, *r) for r in marker)) == len(marker) * INPUT_EVENT.size
    app.touch.read()
    lv.timer_handler()
    touch(288, 196, False)
    advance(320)
    assert app.files_page == 1 and app.current.files_drag_x == 0 and not clicks

print('trace,requested_page,actual_page,expected_click,actual_click')
for seed in range(6):
    for trace in traces(seed):
        app.files_page = trace.page
        app.render()
        advance(320)
        clicks.clear()
        previous = 0
        for t, x, y in trace.samples:
            advance(t - previous)
            touch(x, y, True)
            previous = t
        advance(trace.release_ms - previous)
        touch(x, y, False)
        advance(320)
        actual = app.files_page, len(clicks)
        expected = trace.target, int(trace.kind == 'tap')
        print(f'{trace.name},{expected[0]},{actual[0]},{expected[1]},{actual[1]}')
        if candidate:
            assert actual == expected, (seed, trace.name, actual, expected)
            assert getattr(app.current, 'files_drag_x', 0) == 0


def reset_printing(state='printing'):
    app.close_overlay()
    app.moon.commands.clear()
    app.moon.state['print_stats'] = {'state': state, 'filename': '0.gcode', 'print_duration': 300}
    app.moon.state['display_status'] = {'progress': .38}
    app.pending = None
    app.browse = False
    app.render()
    advance(50)
    assert app.view == ('print', 'print'), app.view


controls = (
    ('Tune', (530, 421), (535, 370), 'printing'),
    ('Pause', (110, 421), (110, 370), 'printing'),
    ('Stop', (700, 421), (700, 370), 'printing'),
    ('Filament', (330, 421), (330, 370), 'printing'),
    ('Menu', (75, 32), (75, 86), 'printing'),
    ('Light', (725, 32), (725, 86), 'printing'),
    ('Resume', (110, 421), (110, 370), 'paused'),
    ('Tune near top edge', (530, 392), (530, 387), 'printing'),
)
for label, origin, outside, state in controls:
    for return_inside in (False, True):
        reset_printing(state)
        touch(*origin, True)
        assert ui.PRESSED_FILLS, label
        advance(60)
        touch(*outside, True)
        if candidate:
            assert not ui.PRESSED_FILLS, label
        advance(1050 if label == 'Stop' else 60)
        if return_inside:
            touch(*origin, True)
            advance(24)
        touch(*(origin if return_inside else outside), False)
        advance(165)
        acted = app.overlay is not None or app.view != ('print', 'print') or bool(app.moon.commands)
        print(f'PRINT {label} return={return_inside} acted={acted}')
        if candidate:
            assert not acted, (label, return_inside, app.moon.commands)

if candidate:
    reset_printing()
    touch(530, 421, True)
    touch(530, 421, False)
    assert app.overlay is not None and not app.moon.commands

    reset_printing()
    touch(110, 421, True)
    touch(110, 421, False)
    assert [kind for kind, _ in app.moon.commands] == ['pause']

    reset_printing()
    touch(700, 421, True)
    advance(1100)
    touch(700, 421, False)
    assert [kind for kind, _ in app.moon.commands] == ['cancel']
    print('PRINT positive controls: Tune opens, Pause and completed Stop fire once')

assert not errors, errors
app.display_pipeline.close()
backing.close()
app.pointer.close()
os.close(read_fd)
os.close(write_fd)
