"""Exercise actual LVGL touch dispatch with the isolated R4 Moonraker fixture."""
import argparse
from collections import Counter
import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
import logging.handlers
import os
from pathlib import Path
import select
import sys
import time

from profile_memory import report, snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('app', type=Path)
    parser.add_argument('--seconds', type=int, default=3600)
    parser.add_argument('--sample', type=int, default=60)
    parser.add_argument('--trace', action='store_true')
    parser.add_argument('--glyphs', type=int)
    parser.add_argument('--image-cache', type=int)
    parser.add_argument('--subset', type=Path)
    parser.add_argument('--mmap-fonts', action='store_true')
    parser.add_argument('--trim', action='store_true')
    parser.add_argument('--verify-recovery', action='store_true')
    args = parser.parse_args()
    root = Path('/home/z/design-host')
    sys.path[:0] = [str(root / 'pylv'), str(args.app.resolve()),
                    str(Path(__file__).resolve().parents[2] / 'design/tools')]
    if args.trace:
        import tracemalloc
        tracemalloc.start()
    import lvgl as lv
    from r4_scenarios import print_state
    fixture_file = Path(os.environ['KOBRA_CAPTURE_DIR']) / 'fixture.py'
    spec = spec_from_file_location('memory_fixture', fixture_file)
    fixture = module_from_spec(spec)
    spec.loader.exec_module(fixture)

    if args.trace:
        report(phase='binding-imported', python_traced_bytes=tracemalloc.get_traced_memory()[0])
    file_handler = logging.handlers.RotatingFileHandler
    logging.handlers.RotatingFileHandler = (
        lambda filename, *a, **kw: file_handler(fixture.ROOT / 'app.log', *a, **kw))
    import main as module
    import moon
    logging.handlers.RotatingFileHandler = file_handler
    if args.trace:
        report(phase='app-imported', python_traced_bytes=tracemalloc.get_traced_memory()[0])

    endpoint = moon.BASE
    moon.BASE = 'http://127.0.0.1:7199'
    fixture.install(module, moon)
    moon.BASE = endpoint
    module.ICONS = str(Path(__file__).resolve().parents[2] / 'design/assets/src-fonts/MaterialIcons-Regular.ttf')
    module.CJK = str(root / 'NotoSansHans-Medium.otf')
    module.App.reset_touch_axes = staticmethod(lambda: None)
    module.App.backlight = lambda self, level: None
    moon.CACHE = str(fixture.ROOT / 'cache')
    if hasattr(module.App, 'create_display_pipeline'):
        module.App.create_display_pipeline = lambda self: None

    ffi = lv.ffi
    fb = ffi.new('uint8_t[]', 800 * 480 * 4)
    point = [0, 0, 0]

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, area, pixels):
        lv._lvgl.lv_display_flush_ready(display)

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(device, data):
        data.point.x, data.point.y, data.state = point

    def display():
        result = lv.display_create(800, 480)
        result.set_color_format(lv.COLOR_FORMAT.XRGB8888)
        result.set_buffers(fb, None, len(fb), lv.DISPLAY_RENDER_MODE.FULL)
        result.set_flush_cb(flush)
        return result

    def evdev(*unused):
        result = lv.indev_create()
        result.set_type(lv.INDEV_TYPE.POINTER)
        result.set_read_cb(read)
        return result

    lv.linux_fbdev_create = display
    lv.linux_fbdev_set_file = lambda *unused: None
    lv.display.set_rotation = lambda *unused: None
    lv.evdev_create = evdev
    lv.evdev_grab_device = lambda *unused: None
    lv.evdev_set_calibration = lambda *unused: None

    ordered = hasattr(module.App, 'create_pointer')
    if ordered:
        import queued_pointer as ev
        pipe_read, pipe_write = os.pipe()

        def create_pointer(app):
            return ev.QueuedPointer(lv, app.disp, 800, 480, app.wake_on_press,
                                    path=f'/proc/self/fd/{pipe_read}', grab=False)

        module.App.create_pointer = create_pointer

        def touch_event(x, y, down):
            events = [(ev.EV_ABS, ev.ABS_MT_SLOT, 0)]
            if down:
                events.extend(((ev.EV_ABS, ev.ABS_MT_X, x + 1), (ev.EV_ABS, ev.ABS_MT_Y, y + 1)))
            events.extend(((ev.EV_ABS, ev.ABS_MT_ID, 1 if down else -1), (ev.EV_SYN, ev.SYN_REPORT, 0)))
            os.write(pipe_write, b''.join(ev.INPUT_EVENT.pack(0, 0, kind, code, value)
                                       for kind, code, value in events))

    if args.glyphs or args.subset or args.mmap_fonts:
        import mmap
        mapped = {}
        original = lv.tiny_ttf_create_file

        def load_font(path, size):
            name = Path(path).name
            if args.subset and (args.subset / name).is_file():
                path = str(args.subset / name)
            if args.mmap_fonts:
                if path not in mapped:
                    with open(path, 'rb') as font:
                        data = mmap.mmap(font.fileno(), 0, access=mmap.ACCESS_READ)
                    mapped[path] = data, ffi.from_buffer('const uint8_t[]', data)
                data, pointer = mapped[path]
                if args.glyphs:
                    return lv.tiny_ttf_create_data_ex(pointer, len(data), size, 0, args.glyphs)
                return lv.tiny_ttf_create_data(pointer, len(data), size)
            if args.glyphs:
                return lv.tiny_ttf_create_file_ex(path, size, 0, args.glyphs)
            return original(path, size)

        lv.tiny_ttf_create_file = load_font

    begin = last = time.monotonic()
    app = module.App()
    thumbnails = getattr(module, '_thumb_cache', None)
    if thumbnails is not None and hasattr(thumbnails, 'pixel_directory'):
        thumbnails.pixel_directory = str(fixture.ROOT / 'thumbnail-pixels')
    if args.image_cache is not None:
        lv.image_cache_resize(args.image_cache, True)
    coverage = Counter()
    checksums = {}
    next_sample = begin + args.sample

    def sample(phase, detailed=False):
        result = snapshot(app, module, detailed=detailed)
        elapsed = round(time.monotonic() - begin, 3)
        if thumbnails is not None:
            result.update(thumbnail_bytes=thumbnails.bytes, thumbnail_entries=len(thumbnails.entries))
        if args.trace:
            result['python_traced_bytes'], result['python_peak_bytes'] = tracemalloc.get_traced_memory()
            if detailed:
                categories = Counter()
                for entry in tracemalloc.take_snapshot().statistics('filename'):
                    source = Path(entry.traceback[0].filename)
                    if source.is_relative_to(args.app.resolve()):
                        category = 'app_python'
                    elif 'lvgl' in source.parts:
                        category = 'lvgl_python_binding'
                    elif 'cffi' in source.parts:
                        category = 'cffi_python'
                    else:
                        category = 'libraries_and_fixture'
                    categories[category] += entry.size
                result['python_trace_categories_bytes'] = categories
        report(phase=phase, seconds=elapsed, coverage=dict(coverage), **result)

    def pump(seconds):
        nonlocal last, next_sample
        end = time.monotonic() + seconds
        while True:
            now = time.monotonic()
            lv.tick_inc(int((now - last) * 1000))
            last = now
            lv.timer_handler()
            if ordered:
                if app.pointer.error is not None:
                    raise app.pointer.error
                descriptors = [app.pointer.fd]
                if hasattr(app, 'ui_wake'):
                    descriptors.append(app.ui_wake.fd)
                ready = select.select(descriptors, [], [], 0)[0]
                if app.pointer.reports.queue or app.pointer.fd in ready:
                    app.touch.read()
                if hasattr(app, 'ui_wake') and app.ui_wake.fd in ready:
                    app.ui_wake.drain()
                    app.request_update()
            if now >= next_sample:
                sample('minute')
                next_sample += args.sample
            if now >= end:
                return
            time.sleep(.01)

    def until(predicate, desc, timeout=6):
        end = time.monotonic() + timeout
        while not predicate() and time.monotonic() < end:
            pump(.08)
        if not predicate():
            raise RuntimeError(f'Expected {desc}, got {app.view}, tab {app.tab}, overlay: {app.overlay is not None}')

    def view(name):
        until(lambda: app.view is not None and app.view[1] == name, name)
        coverage[name] += 1

    def tap(x, y):
        if ordered:
            touch_event(x, y, True)
        else:
            point[:] = [x, y, 1]
        pump(.13)
        if ordered:
            touch_event(x, y, False)
        else:
            point[2] = 0
        pump(.24)
        coverage['taps'] += 1

    def fake(**data):
        pending = fixture.CONFIG.with_suffix('.next')
        pending.write_text(json.dumps(data))
        pending.replace(fixture.CONFIG)

    def route():
        fake()
        view('home')
        until(lambda: len(app.moon.files) >= 8, 'fixture files')
        tap(52, 204)
        view('files')
        until(lambda: any(m.get('thumb') for m in app.moon._meta.values()), 'decoded thumbnail inputs')
        tap(752, 96)
        tap(190, 96)
        tap(190, 96)
        if 'files' not in checksums:
            pump(1.25)
            checksums['files'] = hashlib.sha256(ffi.buffer(fb)).hexdigest()
        tap(52, 44)
        view('home')
        tap(604, 276)
        view('start')
        until(lambda: (app.moon._meta.get(app.start_file) or {}).get('tools'), 'Start metadata')
        pump(.5)
        tap(300, 216)
        until(lambda: app.overlay is not None, 'slot picker')
        coverage['slot_picker'] += 1
        tap(20, 420)
        until(lambda: app.overlay is None, 'slot picker closed')
        tap(52, 124)
        view('filament')
        tap(704, 190)
        tap(52, 284)
        view('controls')
        tap(386, 96)
        tap(52, 438)
        view('settings')
        pump(2.25)
        fake(status=print_state('printing'))
        view('print')
        tap(522, 428)
        until(lambda: app.overlay is not None, 'Tune dialog')
        coverage['tune'] += 1
        tap(399, 314)
        until(lambda: app.overlay is None, 'Tune dialog closed')
        fake(status=print_state('paused', message='Paused on the screen.'))
        until(lambda: app.st()['print_stats']['state'] == 'paused', 'paused telemetry')
        coverage['paused'] += 1
        fake(status=print_state('complete', progress=1))
        view('done')
        tap(690, 428)
        view('home')
        fake(status=print_state('printing'))
        view('print')
        fake(status=print_state('error', message='Heater extruder not heating at expected rate.'))
        view('error')
        fake(down=True)
        view('offline')
        fake()
        view('home')

    sample('startup', detailed=True)
    route()
    if args.verify_recovery:
        normal_offline = app.scr_offline

        def fail_once():
            app.scr_offline = normal_offline
            raise RuntimeError('Injected offline render failure')

        app.scr_offline = fail_once
        fake(down=True)
        view('offline')
        assert app.failed_view == module.VIEWS['offline']
        until(lambda: app.failed_view is None, 'offline view recovered')
        assert app.screens.get(module.VIEWS['offline']) is app.current
        coverage['fallback_recovery'] += 1
        fake()
        view('home')
    sample('warmed', detailed=True)
    while time.monotonic() - begin < args.seconds:
        route()
        if args.trim:
            import ctypes
            ctypes.CDLL(None).malloc_trim(0)
        coverage['cycles'] += 1
    sample('end', detailed=True)
    report(checksums=checksums, coverage=dict(coverage))


if __name__ == '__main__':
    main()
