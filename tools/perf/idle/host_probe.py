"""Paired headless idle measurement using the stock LVGL binding and an offline fixture."""
from collections import Counter
import ctypes
import json
import logging
import logging.handlers
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

sys.path[:0] = [sys.argv[1], '/home/z/design-host/pylv',
                str(Path(__file__).resolve().parent.parent / 'perf-lab')]
os.environ['KOBRA_TAB'] = sys.argv[2]
os.environ['KOBRA_DIM_AFTER'] = sys.argv[4] if len(sys.argv) > 4 else '600'
import fixture
import lvgl as lv
import moon
log_handler = logging.handlers.RotatingFileHandler
try:
    logging.handlers.RotatingFileHandler = lambda *_a, **_kw: logging.StreamHandler(sys.stderr)
    import main as ui
finally:
    logging.handlers.RotatingFileHandler = log_handler

ffi, native = lv.ffi, lv._lvgl
fb = ffi.new('uint8_t[]', 800 * 480 * 4)
read_fd, write_fd = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
point = (764, 450)
offset = 4 * (800 * point[1] + point[0])
started = time.monotonic()
touch_down = False
counts, cpu = Counter(), Counter()
bright = 255
first_press, first_pixels, first_bright = [], [], []


@ffi.callback('uint32_t(void)')
def tick_ms():
    return 1000 + int(1000 * (time.monotonic() - started))


@ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(d, area, pixels):
    native.lv_display_flush_ready(d)
    if first_press and not first_pixels and bytes(fb[offset:offset + 3]) != idle_pixel:
        first_pixels.append((time.monotonic() - first_press[0]) * 1000)


@ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
def input_read(_indev, data):
    global touch_down
    try:
        changed = os.read(read_fd, 4096)
        touch_down = changed[-1] == 1
    except BlockingIOError:
        pass
    data.point.x, data.point.y = point
    data.state = int(touch_down)


def fake_display():
    native.lv_tick_set_cb(tick_ms)
    d = lv.display_create(800, 480)
    native.lv_display_set_color_format(d._pointer, 0x11)
    d.set_buffers(fb, None, len(fb), lv.DISPLAY_RENDER_MODE.FULL)
    d.set_flush_cb(flush)
    return d


def fake_touch(*_):
    indev = lv.indev_create()
    indev.set_type(lv.INDEV_TYPE.POINTER)
    indev.set_read_cb(input_read)
    return indev


def backlight(_app, level):
    global bright
    was_dimmed = bright != 255
    bright = level
    if was_dimmed and level == 255 and first_press:
        first_bright.append((time.monotonic() - first_press[0]) * 1000)


def timed(name, call):
    def measure(*args):
        t0 = time.thread_time_ns()
        try:
            return call(*args)
        finally:
            counts[name] += 1
            cpu[name] += time.thread_time_ns() - t0
    return measure


def threads():
    samples = {}
    for thread in threading.enumerate():
        path = Path('/proc/self/task') / str(thread.native_id)
        try:
            stat = (path / 'schedstat').read_text().split()
            switches = next(row.split()[1] for row in (path / 'status').read_text().splitlines()
                            if row.startswith('voluntary_ctxt_switches:'))
        except FileNotFoundError:
            continue
        samples[thread.name] = (int(stat[0]), int(switches))
    return samples


lv.linux_fbdev_create = fake_display
lv.linux_fbdev_set_file = lambda *_: None
lv.display.set_rotation = lambda *_: None
lv.evdev_create = fake_touch
lv.evdev_grab_device = lv.evdev_set_calibration = lambda *_: None
ui.App.reset_touch_axes = staticmethod(lambda: None)
ui.App.evdev_fd = staticmethod(lambda _: read_fd)
if hasattr(ui.App, 'create_display_pipeline'):
    ui.App.create_display_pipeline = lambda _: None
    if os.environ.get('IDLE_TEST_MEMORY_KIB'):
        import thumb_cache
        mem_kib = int(os.environ['IDLE_TEST_MEMORY_KIB'])
        thumb_cache.available_kib = lambda: mem_kib
if hasattr(ui, 'QueuedPointer'):
    from queued_pointer import INPUT_EVENT
    ui.App.create_pointer = lambda app: ui.QueuedPointer(
        lv, app.disp, 800, 480, app.wake_on_press,
        path=f'/proc/self/fd/{read_fd}', grab=False)
ui.App.backlight = backlight
ui.App.keep_stock_paused = timed('stock-watchdog', lambda _: None)
ui.App.refresh_labels = timed('labels', ui.App.refresh_labels)
ui.App.tick = timed('ui-update', ui.App.tick)
moon.subprocess.run = lambda *_, **__: type('Result', (), {'stdout': ''})()
moon._req = fixture.Replay().request
ui.HERE = '/home/z/design-host/run'
ui.ICONS = '/home/z/kobra/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf'


class TimerHead(ctypes.Structure):
    # Match lv_timer_private.h in the exact Rinkhals host build.
    _fields_ = [('period', ctypes.c_uint32), ('last_run', ctypes.c_uint32), ('callback', ctypes.c_void_p)]


def profile_timer(timer, name):
    ptr = timer._pointer
    head = TimerHead.from_address(int(ffi.cast('uintptr_t', ptr)))
    native_cb = ffi.cast('lv_timer_cb_t', head.callback)
    wrapped = ffi.callback('void(lv_timer_t *)', timed(name, native_cb))
    native.lv_timer_set_cb(ptr, wrapped)
    return wrapped


class Done(Exception):
    pass


with tempfile.TemporaryDirectory(prefix='kobra-idle-host-') as state:
    fixture.prepare(state)
    moon.GCODES = state + '/gcodes'
    moon.CACHE = state + '/cache'
    app = ui.App()
    original_handler = lv.timer_handler
    profile_callbacks = [profile_timer(timer, name) for name, timer in (
        ('refresh', app.disp.get_refr_timer()), ('native-animation', lv.anim_get_timer()),
        ('indev-read', app.touch.get_read_timer()), ('motion', ui.MOTION.timer),
        ('contact', app.contact_timer),
    )]
    if getattr(ui, '_thumb_cache', None) is not None:
        profile_callbacks.append(profile_timer(ui._thumb_cache.timer, 'thumbnails'))
    warm_end = time.monotonic() + float(os.environ.get('IDLE_TEST_WARM_SECONDS', '5'))
    seconds = float(sys.argv[3])
    start_sample = {}
    end_sample = {}
    idle_pixel = b''
    probe_done = False

    def input_probe():
        first_press.append(time.monotonic())
        if hasattr(ui, 'QueuedPointer'):
            def event(kind, code, value):
                return INPUT_EVENT.pack(0, 0, kind, code, value)
            report = event(0, 0, 0)
            os.write(write_fd, event(3, 0x39, 1) + event(3, 0x35, point[0] + 1)
                     + event(3, 0x36, point[1] + 1) + report)
            time.sleep(.32)
            os.write(write_fd, event(3, 0x39, -1) + report)
        else:
            os.write(write_fd, b'\1')
            time.sleep(.32)
            os.write(write_fd, b'\0')

    def measure_then_touch():
        global idle_pixel
        end_sample.update(time=time.monotonic(), cpu=time.process_time_ns(),
                          calls=dict(counts), callback_cpu_ns=dict(cpu), dimmed=bright != 255)
        end_sample['threads'] = threads()
        idle_pixel = bytes(fb[offset:offset + 3])
        input_probe()

    def handler():
        global probe_done
        now = time.monotonic()
        if not start_sample and now >= warm_end:
            ui.button(lv.layer_top(), 716, 414, 80, 62, 'Test', cb=lambda: None)
            lv.refr_now(app.disp)
            counts.clear()
            cpu.clear()
            start_sample.update(time=time.monotonic(), cpu=time.process_time_ns(), threads=threads())
            threading.Timer(seconds, measure_then_touch).start()
        if first_press and (first_pixels or first_bright or now - first_press[0] > .6):
            probe_done = True
            raise Done
        return measured_handler()

    measured_handler = timed('lv-handler', original_handler)
    lv.timer_handler = handler
    try:
        app.run()
    except Done:
        pass
    assert probe_done
    assert first_bright if end_sample['dimmed'] else first_pixels
    span = end_sample['time'] - start_sample['time']
    print(json.dumps({
        'tab': sys.argv[2], 'dimmed': end_sample['dimmed'], 'span_s': span,
        'cpu_pct': (end_sample['cpu'] - start_sample['cpu']) / span * 1e-7,
        'calls_per_s': {k: n / span for k, n in end_sample['calls'].items()},
        'callback_cpu_ms_per_s': {k: n / span / 1e6 for k, n in end_sample['callback_cpu_ns'].items()},
        'threads': {name: {'cpu_ms_per_s': (ns - start_sample['threads'][name][0]) / span / 1e6,
                           'voluntary_switches_per_s': (sw - start_sample['threads'][name][1]) / span}
                    for name, (ns, sw) in end_sample['threads'].items() if name in start_sample['threads']},
        'first_pixels_ms': first_pixels, 'first_bright_ms': first_bright,
    }, sort_keys=True))
