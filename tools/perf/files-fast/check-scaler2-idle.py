"""Run the real idle loop with host LVGL and a cold, offline Files catalog."""
import json
import logging.handlers
import os
from pathlib import Path
import sys
import tempfile
import threading
import time

track = Path(__file__).resolve().parent
sys.path[:0] = [sys.argv[1], str(Path.home() / 'design-host/pylv'),
                str(track.parent / 'perf-lab')]
os.environ.update(KOBRA_TAB='home', KOBRA_DIM_AFTER='1800', KOBRA_INSTANT_NAV_EFFECT='cut')
import fixture
import lvgl as lv
import moon
import thumb_cache as cache

handler = logging.handlers.RotatingFileHandler
logging.handlers.RotatingFileHandler = lambda *_a, **_kw: logging.StreamHandler()
try:
    import main as ui
finally:
    logging.handlers.RotatingFileHandler = handler

ffi, native = lv.ffi, lv._lvgl
fb = ffi.new('uint8_t[]', 800 * 480 * 4)
pipe_read, pipe_write = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
begin = time.monotonic()
observe_frame = lambda: None


@ffi.callback('uint32_t(void)')
def tick_ms():
    return 1000 + int((time.monotonic() - begin) * 1000)


@ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
def flush(display, _area, _pixels):
    if native.lv_display_flush_is_last(display):
        observe_frame()
    native.lv_display_flush_ready(display)


def display():
    native.lv_tick_set_cb(tick_ms)
    d = lv.display_create(800, 480)
    native.lv_display_set_color_format(d._pointer, 0x11)
    d.set_buffers(fb, None, len(fb), lv.DISPLAY_RENDER_MODE.PARTIAL)
    d.set_flush_cb(flush)
    return d


def noop(*_args):
    pass


lv.linux_fbdev_create = display
lv.linux_fbdev_set_file = lv.display.set_rotation = noop
ui.App.create_display_pipeline = ui.App.backlight = ui.App.keep_stock_paused = noop
ui.App.reset_touch_axes = staticmethod(noop)
ui.App.create_pointer = lambda app: ui.QueuedPointer(
    lv, app.disp, 800, 480, app.wake_on_press, path=f'/proc/self/fd/{pipe_read}', grab=False)
moon.Moon._read_net = noop
moon.Moon._subscribe = moon.Moon._initial_status
flow = '--flow' in sys.argv
if flow:
    fixture.NAMES = tuple(f'Calibration bracket {index + 1:02d}.gcode' for index in range(24))
moon._req = fixture.Replay().request
ui.HERE = str(Path.home() / 'design-host/run')
ui.ICONS = str(track.parent.parent / 'design/assets/src-fonts/MaterialIcons-Regular.ttf')
cache.available_kib = lambda: 72_000
counts = {'decode': 0, 'convert': 0}
files_sources = []
decode_path, convert = cache.PngDecoder.decode_path, cache.convert


def counted(name, call):
    def run(*args, **kwargs):
        counts[name] += 1
        return call(*args, **kwargs)
    return run


def decode_files(self, path, identity=None):
    if identity is None:
        counts['decode'] += 1
        files_sources.append(path)
    return decode_path(self, path, identity)


cache.PngDecoder.decode_path = decode_files
cache.convert = counted('convert', convert)
candidate = sys.argv[2] == 'candidate'
duration = float(sys.argv[3]) if len(sys.argv) > 3 and not flow else 60


class Done(Exception):
    pass


with tempfile.TemporaryDirectory(prefix='scaler2-host-idle-') as state:
    fixture.prepare(state)
    moon.GCODES, moon.CACHE = state + '/gcodes', state + '/cache'
    app = ui.App()
    app.moon._schedule_refresh('files')
    app.files_thumbs.directory = state + '/files-pixels'
    if flow:
        sys.path.insert(0, str(track))
        from scaler2_host_flow import run

        def set_observer(observer):
            global observe_frame
            observe_frame = observer

        run(app, lv, files_sources, set_observer, Path(state), pipe_write, '--tap' in sys.argv)
        sys.exit(0)
    warm_at = time.monotonic() + 5
    active, timer, visit_at = 'boot', None, None
    original_handler = lv.timer_handler

    def start_measurement(name):
        global active, timer
        active = name
        start, cpu = time.monotonic(), time.process_time()
        initial = dict(counts)

        def stop_sample():
            elapsed = time.monotonic() - start
            stats = {key: counts[key] - initial[key] for key in counts}
            result.update(kind=name, seconds=elapsed, cpu_pct=(time.process_time() - cpu) * 100 / elapsed,
                          **stats)
            app.ui_wake.notify()

        timer = threading.Timer(duration, stop_sample)
        timer.start()

    result = {}

    def measure():
        global visit_at
        if active == 'boot':
            assert time.monotonic() - begin < 10, (app.view, len(app.moon.files), tuple(app.screens))
        if active == 'boot' and (time.monotonic() >= warm_at and app.view == ('browse', 'home') and
                                 ('browse', 'files') in app.screens and len(app.moon.files) == 12):
            assert not any(counts.values()), counts
            assert app.files_thumbs.ready == {}
            start_measurement('cold_hidden')
        elif result:
            print(json.dumps(result), flush=True)
            assert result['decode'] == result['convert'] == 0, result
            result.clear()
            if active == 'post_files':
                raise Done
            app.nav('files')
            visit_at = time.monotonic()
            if not candidate:
                app.nav('home')
                start_measurement('post_files')
        elif active == 'cold_hidden' and visit_at is not None:
            visible = app.files_thumbs._window[0][:6]
            if len(visible) == 6 and all(key in app.files_thumbs.ready for key, _ in visible):
                print(json.dumps({'kind': 'first_visible_page', 'decode': counts['decode'],
                                  'convert': counts['convert'],
                                  'ms': (time.monotonic() - visit_at) * 1000}), flush=True)
                assert set(files_sources) == {source for _, source in visible}, files_sources
                assert counts['decode'] >= 6 and counts['convert'] >= 6, counts
                app.nav('home')
                start_measurement('post_files')
            else:
                assert time.monotonic() - visit_at < 5, 'visible page did not decode'
        return original_handler()

    lv.timer_handler = measure
    try:
        app.run()
    except Done:
        pass
    finally:
        if timer is not None:
            timer.cancel()
