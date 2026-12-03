"""Profile an app copy against perf-lab's replay and the headless LVGL build."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import cProfile
import ctypes
from functools import wraps
import gc
import importlib.util
import json
import logging.handlers
import os
from pathlib import Path
import pstats
import sys
import tempfile
import threading
import time
import tracemalloc
from types import SimpleNamespace
import zipfile


def stats(samples):
    if not samples:
        return {}
    values = sorted(samples)
    return {name: round(values[min(int(q * len(values)), len(values) - 1)] / 1e6, 4)
            for name, q in (('p50_ms', .5), ('p95_ms', .95), ('max_ms', 1))} | {'n': len(values)}


def profile_report(profile):
    pstats.Stats(profile, stream=sys.stdout).strip_dirs().sort_stats('cumulative').print_stats(18)


def rss_kib():
    with open('/proc/self/status') as status:
        return next(int(line.split()[1]) for line in status if line.startswith('VmRSS:'))


def load_fixture():
    path = Path(__file__).resolve().parents[2] / 'perf-lab' / 'fixture.py'
    spec = importlib.util.spec_from_file_location('lab_fixture', path)
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    return fixture


def run(args, root):
    assets = Path.home() / 'design-host'
    sys.path[:0] = [str(args.app.resolve()), str(assets / 'pylv')]
    os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
    os.environ['KOBRA_LVGL_STOCK'] = '1'
    os.environ['KOBRA_DIM_AFTER'] = '900'
    fixture = load_fixture()
    fixture.prepare(root)
    replay = fixture.Replay()
    sample = root / 'gcodes' / 'hotpath fixture.gcode.3mf'
    with zipfile.ZipFile(sample, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('Metadata/slice_info.config', '<filament id="1" type="PLA" color="#5479e6"/>')
        archive.writestr('Metadata/plate_1.gcode', '; total layer number: 119\n' + '; fixture\n' * 10000)
        archive.write(root / 'gcodes' / 'plate-00-256.png', 'Metadata/plate_1.png')
    os.utime(sample, (1_000_000_000, 1_000_000_000))
    import lvgl as lv
    import moon
    rotating_file = logging.handlers.RotatingFileHandler
    logging.handlers.RotatingFileHandler = lambda _, **kw: rotating_file(root / 'app.log', **kw)
    try:
        import main
    finally:
        logging.handlers.RotatingFileHandler = rotating_file

    main.HERE = str(assets / 'run')
    main.ICONS = str(Path(__file__).resolve().parents[3] / 'design/assets/src-fonts/MaterialIcons-Regular.ttf')
    main.CJK = str(assets / 'NotoSansHans-Medium.otf')
    main.App.reset_touch_axes = staticmethod(lambda: None)
    main.App.backlight = lambda *_: None
    main.App.keep_stock_paused = lambda *_: None
    main.App.reboot = main.App.to_stock = lambda *_a, **_kw: None
    if hasattr(main.App, 'create_display_pipeline'):
        main.App.create_display_pipeline = lambda self: None  # Host has no printer framebuffer.
    moon.GCODES, moon.CACHE = str(root / 'gcodes'), str(root / 'cache')
    moon._req = replay.request

    ui_id = threading.get_ident()
    worker_times = defaultdict(list)

    def instrument(owner, attr):
        if args.mode == 'memory':
            return  # Drop variable-sized diagnostic logs from RSS trials.
        original = getattr(owner, attr, None)
        if original is None:
            return

        @wraps(original)
        def timed(*a, **kw):
            wall = time.monotonic_ns()
            cpu = time.thread_time_ns()
            try:
                return original(*a, **kw)
            finally:
                worker_times[attr, threading.get_ident() == ui_id].append(
                    (time.monotonic_ns() - wall, time.thread_time_ns() - cpu))

        setattr(owner, attr, timed)

    for owner, methods in ((moon, ('_req', '_meta_3mf', '_meta_moonraker', '_prune_cache')),
                           (moon.Moon, ('refresh_files', '_poll_light', '_poll_net', 'meta', 'set_touching')),
                           (json, ('loads',)),
                           (main.App, ('refresh_parts', 'refresh_hidden', 'refresh_labels', 'commit_view'))):
        for method in methods:
            instrument(owner, method)
    if hasattr(main, 'ThumbnailCache'):
        from thumb_cache import PngDecoder
        instrument(PngDecoder, 'decode')
        instrument(main.ThumbnailCache, '_publish')
    if args.thumbnail_worker:
        sys.path.append(str(Path(__file__).resolve().parents[2] / 'pipeline'))
        from thumb_cache import PngDecoder, lower_worker_priority
        instrument(PngDecoder, 'decode')
        decoder = PngDecoder()
        paths = sorted((root / 'gcodes').glob('*.png'))

        def key(path):
            info = path.stat()
            return str(path), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, 120, 68

        thumbs = ThreadPoolExecutor(max_workers=1, initializer=lower_worker_priority)
        thumbnail_keys = [key(path) for path in paths]

    ffi, c = lv.ffi, lv._lvgl
    fb = ffi.new('uint8_t[]', 800 * 480 * 4)
    position = (0, 0, False)
    tap_reads = []
    observed_taps = 0
    injected = None
    gc_pauses = []
    started_gc = {}

    def collect(phase, info):
        key = threading.get_ident(), info['generation']
        now = time.monotonic_ns()
        if phase == 'start':
            started_gc[key] = now
        elif key in started_gc:
            gc_pauses.append((key[0] == ui_id, key[1], now - started_gc.pop(key)))

    probe = None
    if args.probe:
        probe = ctypes.CDLL(str(args.probe.resolve()))
        probe.probe_setup.argtypes = [ctypes.c_size_t]
        probe.probe_wait.argtypes = [ctypes.c_uint]
        probe.probe_wait.restype = ctypes.c_uint64

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, _area, _pixels):
        c.lv_display_flush_ready(display)

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(_device, data):
        nonlocal injected, observed_taps
        x, y, down = position
        if down and injected is not None:
            observed_taps += 1
            if args.mode != 'memory':
                tap_reads.append(time.monotonic_ns() - injected)
            injected = None
        data.point.x, data.point.y, data.state = x, y, int(down)

    def display_create():
        display = lv.display_create(800, 480)
        c.lv_display_set_color_format(display._pointer, 0x11)
        display.set_buffers(fb, None, len(fb), lv.DISPLAY_RENDER_MODE.FULL)
        display.set_flush_cb(flush)
        return display

    def pointer_create(*_):
        device = lv.indev_create()
        device.set_type(lv.INDEV_TYPE.POINTER)
        if probe:
            probe.probe_setup(int(ffi.cast('uintptr_t', read)))
            address = ctypes.cast(probe.probe_read, ctypes.c_void_p).value
            c.lv_indev_set_read_cb(device._pointer, ffi.cast('lv_indev_read_cb_t', address))
        else:
            device.set_read_cb(read)
        return device

    lv.linux_fbdev_create = display_create
    lv.linux_fbdev_set_file = lv.evdev_grab_device = lv.evdev_set_calibration = lambda *_: None
    lv.display.set_rotation = lambda *_: None
    lv.evdev_create = pointer_create
    if hasattr(main, 'QueuedPointer'):
        main.App.create_pointer = lambda app: SimpleNamespace(indev=pointer_create(), close=lambda: None)
    if args.interval:
        sys.setswitchinterval(args.interval)
    gc.callbacks.append(collect)
    if args.mode == 'alloc':
        tracemalloc.start(12)
    app = main.App()
    print('runtime', sys.version.split()[0], 'interval', sys.getswitchinterval(), flush=True)

    ui_profile = cProfile.Profile() if args.mode == 'cpu' else None

    def pump(seconds, fast=False):
        steps = max(1, round(seconds / .01))
        end = time.monotonic()
        for _ in range(steps):
            if not fast:
                end += .01
                delay = end - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
            lv.tick_inc(10)
            if ui_profile is None:
                lv.timer_handler()
            else:
                ui_profile.runcall(lv.timer_handler)

    def tap(x, y, fast=False):
        nonlocal position, injected
        position = (x, y, True)
        injected = time.monotonic_ns()
        pump(.06, fast)
        position = (x, y, False)
        pump(.16, fast)

    pump(4.5)
    assert app.moon.state['online'] and app.view == ('browse', 'home'), app.view
    app.moon.meta(sample.name)
    steps = [('light', 690, 28), ('files', 52, 204), ('page_next', 756, 96), ('page_prev', 684, 96),
             ('sort', 194, 96), ('start', 230, 170), ('slot_picker', 250, 220), ('close_slot', 20, 20),
             ('home', 52, 44), ('filament', 52, 124), ('slot', 704, 186),
             ('controls', 52, 284), ('move_tab', 392, 96), ('settings', 52, 436), ('home', 52, 44)]
    if args.mode == 'memory':
        for _, x, y in steps:
            tap(x, y, True)
        pump(1.5)
        observed_taps = 0
        for index in range(1001):
            if index % 100 == 0:
                if index:
                    pump(.5)
                print('memory', index, rss_kib(), len(gc.get_objects()), gc.get_freeze_count(), flush=True)
            if index < 1000:
                _, x, y = steps[index % len(steps)]
                tap(x, y, True)
        assert observed_taps == 1000, observed_taps
    else:
        before = None
        if args.mode == 'alloc':
            before = tracemalloc.take_snapshot()
            used_at_start = tracemalloc.get_traced_memory()[0]
            tracemalloc.reset_peak()
        for _ in range(args.repeats):
            for name, x, y in steps:
                if args.thumbnail_worker and name == 'files':
                    decodes = [thumbs.submit(decoder.decode, key) for key in thumbnail_keys]
                cpu = time.thread_time_ns()
                tap(x, y)
                if name == 'slot_picker':
                    assert app.overlay is not None, 'Slot picker did not open'
                print('tap', name, round((time.thread_time_ns() - cpu) / 1e6, 4), app.view, flush=True)
        replay.printing = True
        pump(1.5)
        assert app.view == ('print', 'print'), app.view
        replay.step = 1
        pump(1.2)
        assert abs(app.progress() - .405) < .001, app.progress()
        for name, x, y in [('tune', 528, 428), ('close', 400, 312), ('menu', 76, 32), ('home', 52, 44)]:
            tap(x, y)
            print('print tap', name, app.view, flush=True)
        app.back_to_print()
        pump(.5)
        position = (704, 428, True)
        pump(1.3)
        position = (704, 428, False)
        pump(.3)
        assert any(method == 'POST' and path == '/printer/print/cancel' for method, path, _ in replay.posts)
        if ui_profile is not None:
            profile_report(ui_profile)
        if before is not None:
            current, peak = tracemalloc.get_traced_memory()
            print('allocation traced current/peak extra', current - used_at_start, peak - used_at_start)
            for row in tracemalloc.take_snapshot().compare_to(before, 'lineno')[:15]:
                print(row)
    if args.thumbnail_worker:
        thumbs.shutdown()
        assert all(future.result() is not None for future in decodes)
    for (attr, ui), samples in sorted(worker_times.items()):
        print('span', attr, 'ui' if ui else 'worker', 'wall', stats([w for w, _ in samples]),
              'cpu', stats([c for _, c in samples]))
    for ui in (True, False):
        for generation in range(3):
            print('gc', 'ui' if ui else 'worker', generation,
                  stats([pause for is_ui, gen, pause in gc_pauses if is_ui == ui and gen == generation]))
    print('touch_injection_to_read_host', stats(tap_reads))
    if probe:
        print('native_cffi_input_gil_wait', stats([probe.probe_wait(i) for i in range(probe.probe_count())]))
    print('proxy requests', len(replay.posts))
    for name in ('lv_color', 'short_name', 'format_minutes'):
        cached = getattr(getattr(main, name, None), 'cache_info', None)
        if cached:
            print('cache', name, cached())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('app', type=Path)
    parser.add_argument('mode', choices=('cpu', 'alloc', 'memory', 'timing'))
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--interval', type=float)
    parser.add_argument('--probe', type=Path)
    parser.add_argument('--thumbnail-worker', action='store_true', help='Run Pipeline’s libpng worker on Files entry')
    args = parser.parse_args()
    if args.thumbnail_worker and args.mode == 'memory':
        parser.error('--thumbnail-worker requires the interaction run')
    with tempfile.TemporaryDirectory(prefix='hotpath-') as folder:
        run(args, Path(folder))
