"""Measure real LVGL refresh/flush and injected-touch latency on the Kobra panel.

Run only in /tmp/pipeline while holding the panel lock, against the local mock
Moonraker. Timings end at framebuffer flush completion, before panel scanout.
"""
import json
import fcntl
import signal
import os
import random
import statistics
import struct
import subprocess
import sys
import time
import types
from pathlib import Path

from bench_memory import require_headroom

ROOT = Path(__file__).resolve().parent
CAPTURES = Path('/useremain/tmp/pipeline/captures')


def require_panel_lock():
    if os.environ.get('KOBRA_MOONRAKER') != 'http://127.0.0.1:7199':
        raise RuntimeError('Use the local fake Moonraker on port 7199')
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'pipeline':
        raise RuntimeError('Acquire the pipeline panel lock before running this')


def tap_trace(wake=False):
    require_panel_lock()
    import ctypes

    # Stop injection if the benchmark exits before this subprocess.
    parent = os.getppid()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(130))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, int(signal.SIGTERM), 0, 0, 0) != 0 or os.getppid() != parent:
        raise RuntimeError('cannot attach touch injector to benchmark lifetime')
    rng = random.Random(85)
    with open('/dev/input/event0', 'wb', buffering=0) as touch:
        def frame(events):
            payload = b''.join(struct.pack('llHHi', 0, 0, *event) for event in events)
            now = time.monotonic_ns()
            touch.write(payload + struct.pack('llHHi', 0, 0, 0, 0, 0))
            return now

        for i in range(2 if wake else 20):
            time.sleep((.25 if i == 0 else .6) if wake else rng.uniform(.111, .199))
            try:
                start = frame([(3, 0x2f, 0), (3, 0x39, 4021 + i),
                               (3, 0x35, 439), (3, 0x36, 259), (1, 0x14a, 1)])
                print(start, flush=True)
                time.sleep(.11)
            finally:
                frame([(3, 0x2f, 0), (3, 0x39, -1), (1, 0x14a, 0)])


def distribution(values):
    if not values:
        return None
    values = sorted(values)
    return [round(statistics.median(values), 3), round(values[(len(values) - 1) * 95 // 100], 3),
            round(values[-1], 3)]


def rss_kib():
    for line in Path('/proc/self/status').read_text().splitlines():
        if line.startswith('VmRSS:'):
            return int(line.split()[1])


def watched_processes():
    watched = {}
    for entry in Path('/proc').glob('[0-9]*/comm'):
        try:
            name = entry.read_text().strip()
        except OSError:
            continue
        if any(token in name.lower() for token in ('gklib', 'camera', 'mjpg', 'klipper')):
            watched[entry.parent / 'stat'] = name
    return watched


def scheduler_sample(watched):
    samples = {}
    for stat, name in watched.items():
        try:
            fields = stat.read_text().rsplit(') ', 1)[1].split()
            samples[stat] = name, int(fields[16]), int(fields[11]) + int(fields[12])
        except OSError:
            pass
    return samples


def system_sample():
    with open('/proc/stat', 'r') as stat:
        times = [int(field) for field in stat.readline().split()[1:9]]
    return sum(times), times[3]


def use_kms_transfer(direct):
    kms_file = ROOT / 'kms_display.py'
    kms_source = kms_file.read_text()
    copy_call = 'self.copy(page, *current)'
    direct_call = 'rotate(pixels, page + offset, width, height, source_stride, 3200)'
    before, after = (copy_call, direct_call) if direct else (direct_call, copy_call)
    if after in kms_source:
        return
    if kms_source.count(before) != 1:
        raise RuntimeError('Could not locate the KMS damage transfer for this comparison')
    kms_source = kms_source.replace(before, after)
    variant = types.ModuleType('kms_display')
    exec(compile(kms_source, str(kms_file), 'exec'), variant.__dict__)
    sys.modules['kms_display'] = variant


def run(module_file):
    require_panel_lock()
    min_available = require_headroom()
    transfer = os.environ.get('KMS_TRANSFER')
    if transfer:
        use_kms_transfer(transfer == 'direct')
    source = (ROOT / module_file).read_text()
    source = source.replace('/tmp/kobra-ui.log', str(ROOT / 'app.log'))
    source = source.replace('/tmp/kobra-ui-app.pid', str(ROOT / 'app.pid'))
    app_module = types.ModuleType('bench_app')
    app_module.__file__ = str(ROOT / module_file)
    exec(compile(source, app_module.__file__, 'exec'), app_module.__dict__)
    lv = app_module.lv
    sys.modules['moon'].CACHE = '/useremain/tmp/pipeline/thumbnails'
    app_module.App.keep_stock_paused = lambda self: None

    def require_grab(device):
        # The binding's grab wrapper logs ioctl errors and returns void. Use the
        # exact descriptor opened by LVGL so a busy device aborts before injection.
        handles = []
        for path in Path('/proc/self/fd').iterdir():
            try:
                if os.readlink(path) == '/dev/input/event0':
                    handles.append(int(path.name))
            except FileNotFoundError:
                pass
        if len(handles) != 1:
            raise RuntimeError(f'Expected one LVGL evdev descriptor, found {handles}')
        fcntl.ioctl(handles[0], 0x40044590, 1)  # EVIOCGRAB, ARM int

    lv.evdev_grab_device = require_grab

    def framebuffer(app):
        pipeline = getattr(app, 'display_pipeline', None)
        if pipeline is not None and pipeline.scanout is not None:
            scanout = pipeline.scanout
            pipeline.present()
            if scanout.front is None:
                raise RuntimeError('No DRM page was presented')
            page_id, page, _ = scanout.pages[scanout.front]
            if scanout.device.read_crtc(scanout.device.original.crtc_id).buffer_id != page_id:
                raise RuntimeError('CRTC is scanning a different page')
            return page[:800 * 480 * 4], 'drm'
        with open('/dev/fb0', 'rb', buffering=0) as panel:
            return panel.read(800 * 480 * 4), 'fbdev'

    if os.environ.get('BOOT_CHECK'):
        backlight = app_module.App.backlight

        CAPTURES.mkdir(parents=True, exist_ok=True)
        import hashlib
        boot_before = hashlib.sha256(framebuffer(None)[0]).digest()
        brightness = []

        def record_backlight(self, value):
            backlight(self, value)
            if value == 255:
                capture_time = now_ns()
                pixels, source = framebuffer(self)
                brightness.append((capture_time, hashlib.sha256(pixels).digest(), source))
                name = 'boot' if len(brightness) == 1 else 'wake'
                (CAPTURES / (name + '.fb')).write_bytes(pixels)

        now_ns = time.monotonic_ns
        app_module.App.backlight = record_backlight

    def blocked(*args, **kwargs):
        raise RuntimeError('printer reboot disabled during benchmarks')

    app_module.App.reboot = app_module.App.to_stock = app_module.App.delete_file = blocked
    if os.environ.get('DISPLAY_THUMBS'):
        from thumb_cache import ThumbnailCache
        thumbs = ThumbnailCache(lv)
        original_thumbnail = app_module.thumb_box

        def thumbnail(p, x, y, w, h, m, small=False, bg=0x121418):
            m = m or {}
            key = 'thumb_small' if small and m.get('thumb_small') else 'thumb'
            src = m.get(key)
            try:
                stat = os.stat(src) if src else None
            except OSError:
                stat = None
            if stat is None:
                return original_thumbnail(p, x, y, w, h, m, small, bg)
            obj = app_module.box(p, x, y, w, h, bg=bg, r=14)
            obj.set_style_clip_corner(True, 0)
            tw, th = m.get(key + '_w') or w, m.get(key + '_h') or h
            factor = min(w / tw, h / th, 2.0)
            im = lv.image(obj)
            scale = int(256 * factor) if abs(factor - 1) > .02 else 256
            if not thumbs.apply(im, src, stat, w, h, scale):
                im.set_src(src)
                im.set_scale(scale)
            im.center()
            return obj

        app_module.thumb_box = thumbnail
    if os.environ.get('FONT_MAP'):
        import mmap
        maps = {}
        file_font = lv.tiny_ttf_create_file

        def mapped_font(path, size):
            if path not in maps:
                with open(path, 'rb') as source:
                    data = mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ)
                maps[path] = (data, lv.ffi.from_buffer('const uint8_t[]', data))
            data, pointer = maps[path]
            return lv.tiny_ttf_create_data(pointer, len(data), size) or file_font(path, size)

        lv.tiny_ttf_create_file = mapped_font
    if os.environ.get('GLYPHS'):
        glyphs = int(os.environ['GLYPHS'])
        lv.tiny_ttf_create_file = lambda path, size: lv.tiny_ttf_create_file_ex(
            path, size, lv.FONT_KERNING.NORMAL, glyphs)
    if os.environ.get('FBDEV_ONLY'):
        pipeline_type = app_module.DisplayPipeline
        app_module.DisplayPipeline = lambda *args: pipeline_type(*args, atomic=False)
    app = app_module.App()
    pipeline = getattr(app, 'display_pipeline', None)
    scanout = pipeline.scanout if pipeline is not None else None
    if os.environ.get('KMS_REQUIRED') and scanout is None:
        raise RuntimeError('Expected active DRM scanout but app fell back to fbdev')
    presentations = []
    if scanout is not None:
        queue, wait_flip = scanout.device.queue, scanout.device.wait
        queued = None

        def trace_queue(page):
            nonlocal queued
            queued = time.monotonic_ns()
            queue(page)

        def trace_wait():
            timestamp = wait_flip()
            if queued is not None:
                presentations.append((queued, timestamp))
            return timestamp

        scanout.device.queue, scanout.device.wait = trace_queue, trace_wait
    if os.environ.get('REFR'):
        app.disp.get_refr_timer().set_period(int(os.environ['REFR']))
    if os.environ.get('INPUT'):
        app.touch.get_read_timer().set_period(int(os.environ['INPUT']))
    if os.environ.get('IMAGE_CACHE'):
        lv.image_cache_resize(int(os.environ['IMAGE_CACHE']), True)
    if os.environ.get('UI_PRIORITY'):
        os.setpriority(os.PRIO_PROCESS, 0, int(os.environ['UI_PRIORITY']))
    if os.environ.get('GIL'):
        sys.setswitchinterval(float(os.environ['GIL']))
    watched = watched_processes()
    buf = None
    mode = os.environ.get('MODE') or 'partial'
    if os.environ.get('DRAW_ROWS'):
        rows = int(os.environ['DRAW_ROWS'])
        size = 800 * rows * 4
        count = int(os.environ.get('DRAW_COUNT') or 1)
        buf = [lv.ffi.new('uint64_t[]', size // 8) for _ in range(count)]
        app.disp.set_buffers(buf[0], buf[1] if count > 1 else None, size,
                             getattr(lv.DISPLAY_RENDER_MODE, mode.upper()))
    drm_failures = []
    if os.environ.get('FLUSH'):
        if os.environ['FLUSH'] == 'drm':
            from drm_flip import install
            flush_resources, drm_failures = install(lv, app.disp)
        else:
            from fb_experiment import install
            flush_resources = install(lv, app, os.environ['FLUSH'], mode)
    fmt = app.disp.get_buf_active()._pointer[0].header
    print('setup', json.dumps(dict(cache=lv.image_cache_is_enabled(), w=fmt.w, h=fmt.h,
                                   stride=fmt.stride, cf=fmt.cf, rss=rss_kib(), nice=os.nice(0),
                                   scanout='drm' if scanout is not None else 'fbdev',
                                   services=[(name, nice) for name, nice, _ in scheduler_sample(watched).values()])),
          flush=True)
    if os.environ.get('DEADLINE') == '1':
        def run_deadline():
            while True:
                delay = lv.timer_handler()
                time.sleep(min(.05, max(.001, delay / 1000)))
        app.run = run_deadline

    now_ns = time.monotonic_ns
    state = {}
    if os.environ.get('MOON_TRACE'):
        import threading
        import zipfile
        work = []

        def measure(name, orig):
            def wrapped(*args, **kwargs):
                start = now_ns()
                cpu_start = time.thread_time_ns()
                try:
                    return orig(*args, **kwargs)
                finally:
                    work.append((name, threading.get_ident(), (now_ns() - start) / 1e6,
                                 (time.thread_time_ns() - cpu_start) / 1e6))
            return wrapped

        json.loads = measure('json', json.loads)
        zipfile.ZipExtFile.read = measure('zip', zipfile.ZipExtFile.read)
    frames, presses, nav_changes, nav_pairs = [], [], [], []
    touch_proc = None
    touch_log = None
    test_button = None
    stage = None
    wake_clicks = []
    service_cpu_start = {}

    def display_event(code):
        def record(_):
            now = now_ns()
            if code == 'REFR_START':
                state.update(start=now, flush=0, count=0)
            elif code == 'FLUSH_START':
                state['flush_start'] = now
            elif code == 'FLUSH_FINISH':
                state['flush'] += now - state['flush_start']
                state['count'] += 1
            elif state.get('count'):
                frames.append((now, (now - state['start']) / 1e6, state['flush'] / 1e6, state['count']))
        return record

    for code in ('REFR_START', 'REFR_READY', 'FLUSH_START', 'FLUSH_FINISH'):
        app.disp.add_event_cb(display_event(code), getattr(lv.EVENT_CODE, code), None)

    def begin(name, length):
        nonlocal stage, service_cpu_start
        stage = (name, now_ns(), length, time.process_time(), time.thread_time(), rss_kib(), system_sample())
        service_cpu_start = scheduler_sample(watched)
        frames.clear()
        print('begin', name, flush=True)

    def summarize():
        if pipeline is not None:
            pipeline.present()
        name, start, _, cpu, thread, rss, (ticks_start, idle_start) = stage
        seconds = (now_ns() - start) / 1e9
        ticks, idle = system_sample()
        intervals = [(b[0] - a[0]) / 1e6 for a, b in zip(frames, frames[1:])]
        stats = dict(frames=len(frames), fps=round(len(frames) / seconds, 2), ms=distribution(intervals),
                     render_flush_ms=distribution([x[1] for x in frames]),
                     flush_ms=distribution([x[2] for x in frames]), chunks=distribution([x[3] for x in frames]),
                     cpu=round(100 * (time.process_time() - cpu) / seconds, 2),
                     ui_cpu=round(100 * (time.thread_time() - thread) / seconds, 2),
                     rss_start=rss, rss_end=rss_kib(), min_available_kib=min_available,
                     system_idle_pct=round(100 * (idle - idle_start) / max(1, ticks - ticks_start), 2))
        clock_hz = os.sysconf('SC_CLK_TCK')
        stats['service_cpu_pct'] = {f'{name}:{stat.parent.name}': round(
            100 * (ticks - service_cpu_start[stat][2]) / (seconds * clock_hz), 2)
            for stat, (name, _, ticks) in scheduler_sample(watched).items() if stat in service_cpu_start}
        shown = [(queued, visible) for queued, visible in presentations if queued >= start]
        if scanout is not None:
            stats.update(presented=len(shown), submit_to_scanout_ms=distribution([
                (visible - queued) / 1e6 for queued, visible in shown]))
        if name == 'touch':
            events = [int(x) for x in (ROOT / 'touch.trace').read_text().splitlines()]
            injected_ms = []
            flushed_ms = []
            presented_ms = []
            for idx, event in enumerate(events):
                bound = events[idx + 1] if idx + 1 < len(events) else float('inf')
                hit = next((t for t in presses if event <= t < bound), None)
                if hit is None:
                    continue
                finish = next((f[0] for f in frames if f[0] >= hit), None)
                if finish is not None:
                    flushed_ms.append((finish - event) / 1e6)
                visible = next((visible for queued, visible in shown if queued >= hit), None)
                if visible is not None:
                    presented_ms.append((visible - event) / 1e6)
                injected_ms.append((hit - event) / 1e6)
            stats.update(injected=len(events), hits=len(injected_ms), press_ms=distribution(injected_ms),
                         touch_flush_ms=distribution(flushed_ms))
            if scanout is not None:
                stats['touch_scanout_ms'] = distribution(presented_ms)
        if name == 'idle' and os.environ.get('SNAPSHOT'):
            CAPTURES.mkdir(parents=True, exist_ok=True)
            (CAPTURES / os.environ['SNAPSHOT']).write_bytes(framebuffer(app)[0])
        if name == 'navigation':
            if os.environ.get('DISPLAY_THUMBS'):
                stats['display_thumbs'] = [len(thumbs.entries), thumbs.bytes]
            stats['build_ms'] = distribution([t[2] for t in nav_pairs])
            stats['change_flush_ms'] = distribution([(t[1] - t[0]) / 1e6 for t in nav_pairs])
            stats['directions_ms'] = {v: distribution([(t[1] - t[0]) / 1e6 for t in nav_pairs if t[3] == v])
                                      for v in ('home', 'files')}
        print(name, json.dumps(stats), flush=True)

    quick = bool(os.environ.get('QUICK'))
    boot_check = bool(os.environ.get('BOOT_CHECK'))
    deadline = now_ns() + (4_000_000_000 if quick else 5_000_000_000)
    memory_check = 0
    next_change = 0
    counter = 0
    original = lv.timer_handler

    def handler():
        nonlocal deadline, memory_check, min_available, next_change, counter, test_button, touch_proc, touch_log
        if stage and stage[0] == 'navigation':
            if now_ns() >= next_change:
                view = 'files' if counter % 2 == 0 else 'home'
                start = now_ns()
                app.go(view)
                nav_changes.append((start, (now_ns() - start) / 1e6, len(frames), view))
                next_change = now_ns() + 450_000_000
                counter += 1
        result = original()
        if drm_failures:
            raise drm_failures[0]
        if scanout is not None and pipeline.scanout is None:
            raise RuntimeError('Atomic scanout fell back during the workload')
        now = now_ns()
        if now >= memory_check:
            min_available = min(min_available, require_headroom())
            memory_check = now + 1_000_000_000
        if stage and stage[0] == 'navigation' and nav_changes and len(frames) > nav_changes[0][2]:
            start, build_ms, idx, view = nav_changes.pop(0)
            nav_pairs.append((start, frames[idx][0], build_ms, view))
        if now < deadline:
            return result
        if stage and stage[0] in ('touch', 'wake') and touch_proc.poll() is None:
            return result
        if stage is None:
            if boot_check:
                test_button = app_module.box(lv.layer_top(), 240, 184, 240, 72, bg=0x1c1f24, r=16)
                app_module.tap(test_button, lambda: wake_clicks.append(now_ns()), pressed=0x353a42)
                lv.refr_now(app.disp)
                app.dim()
                touch_log = open(ROOT / 'wake.trace', 'w')
                touch_proc = subprocess.Popen([sys.executable, __file__, '--wake-taps'], stdout=touch_log)
                begin('wake', 2)
            else:
                begin('idle', 1 if quick else 3)
        else:
            name = stage[0]
            summarize()
            if name == 'idle':
                # A 1 ms invalidation timer keeps the refresh timer fed continuously.
                # Its callback updates an inert rectangle on the real Home screen.
                test_button = app_module.box(lv.layer_top(), 240, 184, 240, 72, bg=0x1c1f24, r=16)
                app_module.tap(test_button, lambda: None, pressed=0x353a42)
                counter = 0
                def redraw(_):
                    nonlocal counter
                    if stage[0] == 'partial':
                        test_button.set_style_bg_color(lv.color_hex(0x222222 + counter % 2), 0)
                    elif stage[0] == 'full':
                        app.scr.invalidate()
                    counter += 1
                timer = lv.timer_create(redraw, 1, None)
                state['stimulus'] = timer
                begin('partial', 2 if quick else 3)
            elif name == 'partial':
                test_button.delete()
                begin('full', 2 if quick else 4)
            elif name == 'full':
                if quick or os.environ.get('SNAPSHOT'):
                    sys.exit(0)
                state['stimulus'].delete()
                test_button = app_module.box(lv.layer_top(), 240, 184, 240, 72, bg=0x1c1f24, r=16)
                app_module.tap(test_button, lambda: None, pressed=0x353a42)
                test_button.add_event_cb(lambda _: presses.append(now_ns()), lv.EVENT_CODE.PRESSED, None)
                touch_log = open(ROOT / 'touch.trace', 'w')
                touch_proc = subprocess.Popen([sys.executable, __file__, '--tap'], stdout=touch_log)
                begin('touch', 7)
            elif name == 'touch':
                if touch_proc.poll() != 0:
                    raise RuntimeError('touch trace failed')
                touch_log.close()
                test_button.delete()
                next_change = now
                counter = 0
                begin('navigation', 10)
            elif name == 'navigation':
                if os.environ.get('MOON_TRACE'):
                    print('moon', json.dumps({k: dict(ms=distribution([t[2] for t in work if t[0] == k]),
                                                       cpu_ms=distribution([t[3] for t in work if t[0] == k]),
                                                       count=sum(t[0] == k for t in work))
                                              for k in ('json', 'zip')}), flush=True)
                sys.exit(0)
            elif name == 'wake':
                if touch_proc.poll() != 0:
                    raise RuntimeError('wake touch trace failed')
                touch_log.close()
                events = [int(line) for line in (ROOT / 'wake.trace').read_text().splitlines()]
                if len(brightness) != 2 or len(events) != 2:
                    raise RuntimeError(f'Unexpected wake events: {len(brightness)} brightens and {len(events)} taps')
                start, wake = brightness
                print('wake_check', json.dumps(dict(first_frame_changed=start[1] != boot_before,
                                                    boot_scanout=start[2], wake_scanout=wake[2],
                                                    wake_to_bright_ms=(wake[0] - events[0]) / 1e6,
                                                    clicks=len(wake_clicks),
                                                    first_tap_swallowed=(len(wake_clicks) == 1 and wake_clicks[0] > events[1]),
                                                    backlight=Path('/sys/class/backlight/backlight/brightness').read_text().strip())),
                      flush=True)
                sys.exit(0)
        deadline = now_ns() + int(stage[2] * 1e9)
        return result

    lv.timer_handler = handler
    app.run()


if __name__ == '__main__':
    if sys.argv[1:] in (['--tap'], ['--wake-taps']):
        tap_trace(wake=sys.argv[1] == '--wake-taps')
    else:
        run(sys.argv[1] if len(sys.argv) > 1 else 'main.py')
