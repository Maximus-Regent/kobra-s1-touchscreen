"""Inject native evdev records through the project's App and LVGL dispatcher."""

import logging
import logging.handlers
import os
import threading
import time
from types import SimpleNamespace

import lvgl as lv

logging.handlers.RotatingFileHandler = lambda *_a, **_kw: logging.NullHandler()
import main as ui
from queued_pointer import INPUT_EVENT, QueuedPointer


class Moon:
    def __init__(self):
        self.state = {'online': True, 'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'standby'}}
        self.busy, self.net = {}, {}
        self.files = self.history = []
        self.files_ver = self.meta_ver = 0
        self.light = False
        self.notice = self.offline_since = None

    def set_touching(self, _):
        pass

    def refresh_files_on_open(self):
        pass


def ignore(*_):
    pass


pixels = lv.ffi.new('uint8_t[]', ui.W * ui.H * 4)


@lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(display_pointer, _area, _pixels):
    lv._lvgl.lv_display_flush_ready(display_pointer)


def display():
    lv.tick_set_cb(lambda: int(time.monotonic() * 1000) & 0xffffffff)
    result = lv.display_create(ui.W, ui.H)
    result.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    result.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.FULL)
    result.set_flush_cb(flush)
    return result


ui.Moon = Moon
ui.App.reset_touch_axes = ui.App.keep_stock_paused = ui.App.backlight = ignore
ui.font = lambda *_: lv.font_get_default()
lv.linux_fbdev_create = display
lv.linux_fbdev_set_file = ignore
read_fd, write_fd = os.pipe()
path = f'/proc/self/fd/{read_fd}'
mode = os.environ.get('POINTER_MODE', 'queued')
if mode == 'queued':
    ui.App.create_pointer = lambda self: QueuedPointer(
        lv, self.disp, ui.W, ui.H, self.wake_on_press, path=path, grab=False)
else:
    def stock_pointer(self):
        indev = lv.evdev_create(lv.INDEV_TYPE.POINTER, path)
        indev.set_display(self.disp)
        lv.evdev_set_calibration(indev, 0, 0, ui.W, ui.H)
        return SimpleNamespace(indev=indev, fd=read_fd, reports=SimpleNamespace(queue=[]), error=None, close=indev.delete)

    ui.App.create_pointer = stock_pointer

app = ui.App()
assert app.view == ('browse', 'home') and not app.dimmed
# The original stock reader uses its own timer. Drive it only through the
# same readiness path here so both readers get one chance per input batch.
if mode == 'stock':
    app.touch.get_read_timer().pause()

before_prebuild = threading.Event()
primary_finished = threading.Event()
observe = {}
errors = []
build_files = app.scr_files


def prebuild_files():
    if not before_prebuild.is_set():
        assert app.current is not app.screens[('browse', 'home')]
        observe['build_start'] = time.monotonic()
        before_prebuild.set()
        time.sleep(.285)
        observe['build_end'] = time.monotonic()
    build_files()


app.scr_files = prebuild_files


def emit(down, y, tracking, x=52):
    t = time.time()
    events = [(3, 0x2f, 0), (3, 0x39, tracking if down else -1)]
    if down:
        events.extend(((3, 0x35, ui.W - x), (3, 0x36, ui.H - y)))
    events += [(1, 0x14a, int(down)), (0, 0, 0)]
    raw = b''.join(INPUT_EVENT.pack(int(t), int(t % 1 * 1e6), *event) for event in events)
    assert os.write(write_fd, raw) == len(raw)


def tap(y, tracking):
    emit(True, y, tracking)
    time.sleep(.14)
    emit(False, y, tracking)


def await_view(view):
    deadline = time.monotonic() + 1.2
    while time.monotonic() < deadline:
        if app.view == ('browse', view):
            return
        time.sleep(.005)
    raise AssertionError((view, app.view))


def inject():
    try:
        time.sleep(.5)
        observe['startup_at'] = time.monotonic()
        tap(126, 11)
        await_view('filament')
        tap(46, 12)
        await_view('home')
        assert before_prebuild.wait(4), 'idle prebuild never started'
        observe['down'] = time.monotonic()
        tap(286, 13)
        observe['up'] = time.monotonic()
        if mode == 'queued':
            await_view('controls')
            observe['after_prebuild'] = app.view[1]
            for down in (True, False):
                emit(down, 206, 14)
            for down in (True, False):
                emit(down, 80, 15, x=275)
            await_view('files')
            deadline = time.monotonic() + .5
            while app.sort != 'name' and time.monotonic() < deadline:
                time.sleep(.005)
            assert app.sort == 'name', 'second queued tap used the wrong root'
            app.dim()
            tap(46, 16)
            assert app.view == ('browse', 'files') and not app.dimmed, 'wake contact navigated'
            time.sleep(.15)
            tap(46, 17)
            await_view('home')
        else:
            time.sleep(.5)
            assert app.view == ('browse', 'home'), app.view
            observe['after_prebuild'] = app.view[1]
    except BaseException as exc:
        errors.append(exc)
    finally:
        primary_finished.set()


class Done(Exception):
    pass


select_wait = ui.select.select


def wait_for_input(readers, writers, exceptions, seconds):
    if primary_finished.is_set():
        raise Done
    return select_wait(readers, writers, exceptions, seconds)


ui.select.select = wait_for_input
injector = threading.Thread(target=inject, daemon=True)
started = time.monotonic()
injector.start()
try:
    app.run()
except Done:
    pass
finally:
    injector.join(timeout=2)
    os.close(read_fd)
    os.close(write_fd)
if errors:
    raise errors[0]
assert .49 <= observe['startup_at'] - started < .65, observe
assert observe['build_start'] <= observe['down'] < observe['up'] <= observe['build_end'], observe
print(f'{mode}: Filament tap at +{observe["startup_at"] - started:.3f}s opened the view. '
      f'Both Controls edges landed inside prebuild; resulting view was {observe["after_prebuild"]}.')
if mode == 'queued':
    print('Two additional backlogged contacts selected Files and then its Sort control in order.')
    print('Wake contact left Files open. A follow-up tap after 150 ms opened Home.')
