"""Host display and evdev substitutes around the actual staged app and probe."""
import mmap
import os
from pathlib import Path
import signal
import sys
import threading
from types import SimpleNamespace
import time


tools = Path(sys.argv[1])
sys.path[:0] = [str(Path.cwd()), str(tools), '/home/z/design-host/pylv']
import lvgl as lv
import main
from queued_pointer import QueuedPointer

# WSL lacks CAP_SYS_NICE after lowering a thread's priority. The fixture keeps
# the production policy state machine and emulates only its scheduler operation.
from ui_priority import Foreground
Foreground.set_nice = lambda self, value: None

if available := os.environ.get('PANEL_DRY_AVAILABLE_KIB'):
    import thumb_cache
    thumb_cache.available_kib = lambda: int(available)
if Path.cwd().name == 'l8-kms' and (stub := os.environ.get('PANEL_DRY_SCALER_STUB_DIR')):
    import files_thumb_pixels
    files_thumb_pixels.VENDOR_LIB = stub

if (os.environ.get('PANEL_DRY_PROFILE_SCALER') == '1' and Path.cwd().name == 'l8-kms'
        and 'probe' not in sys.argv[2:]):
    import files_thumb_pixels

    area_downscale = files_thumb_pixels.area_downscale

    def profile_area(*args, **kwargs):
        start, cpu = time.monotonic(), time.thread_time()
        current_app = globals().get('app')
        view = current_app.view[1] if current_app is not None else 'startup'
        try:
            return area_downscale(*args, **kwargs)
        finally:
            print(f'area start={start:.6f} duration={time.monotonic() - start:.6f} '
                  f'cpu={time.thread_time() - cpu:.6f} tid={threading.get_native_id()} '
                  f'view={view}', flush=True)

    files_thumb_pixels.area_downscale = profile_area


SIZE, STRIDE = 800 * 480 * 4, 800 * 4
RUN = Path(os.environ['KOBRA_CAPTURE_DIR' if 'design' in sys.argv[2:] else 'KOBRA_BENCH_RUN'])
ffi, native = lv.ffi, lv._lvgl
shadow = ffi.new('uint8_t[]', SIZE)
buffer = ffi.new('uint8_t[]', SIZE)
snapshot_scratch = ffi.new('uint8_t[]', SIZE)
fmt = lv.COLOR_FORMAT.XRGB8888.value
rotation = lv.DISPLAY_ROTATION._180.value
keeper = os.open(RUN / 'input.fifo', os.O_RDWR | os.O_NONBLOCK)
started = time.monotonic_ns()
front = 0
maps = []
for i in (1, 2):
    with (RUN / f'frame-{i}').open('w+b') as output:
        output.truncate(SIZE)
        maps.append(mmap.mmap(output.fileno(), SIZE))


@ffi.callback('uint32_t(void)')
def clock():
    return (time.monotonic_ns() - started) // 1_000_000


def publish(pixels):
    global front
    front = (front % 2) + 1
    maps[front - 1][:] = ffi.buffer(pixels, SIZE)
    pending = RUN / 'front.next'
    pending.write_text(str(front))
    pending.replace(RUN / 'front')


@ffi.callback('void(lv_display_t*, lv_area_t*, uint8_t*)')
def flush(d, a, p):
    area = a[0]
    offset = ((479 - area.y2) * 800 + 799 - area.x2) * 4
    stride = native.lv_display_get_buf_active(d).header.stride
    native.lv_draw_sw_rotate(p, shadow + offset, area.x2 - area.x1 + 1, area.y2 - area.y1 + 1,
                             stride, STRIDE, rotation, fmt)
    if native.lv_display_flush_is_last(d):
        publish(shadow)
    native.lv_display_flush_ready(d)


def display():
    native.lv_tick_set_cb(clock)
    result = lv.display_create(800, 480)
    result.set_color_format(lv.COLOR_FORMAT.XRGB8888)
    result.set_buffers(buffer, None, SIZE, lv.DISPLAY_RENDER_MODE.PARTIAL)
    result.set_flush_cb(flush)
    return result


class EmulatedScanout:
    busy = False

    def __init__(self):
        self._front = None
        self._pages = [(SimpleNamespace(fb_id=i), None) for i in (1, 2)]
        self._device = SimpleNamespace(original=SimpleNamespace(crtc_id=66),
                                       read_crtc=lambda _: SimpleNamespace(buffer_id=front))

    def allocate_snapshot(self):
        return SimpleNamespace(pixels=ffi.new('uint8_t[]', SIZE), sync=lambda **_: None)

    def snapshot_writable(self, _page):
        return True

    def release_snapshot(self, _page):
        return True

    def present_snapshot(self, page):
        ffi.memmove(shadow, page.pixels, SIZE)
        publish(shadow)
        return True

    def collect_flip(self, **_):
        return None


def pipeline(_app):
    def present(**_):
        first = RUN / 'first-present'
        if not first.exists():
            first.write_text(str(time.monotonic()))

    return SimpleNamespace(scanout=EmulatedScanout(), snapshot_scratch=snapshot_scratch,
                           drm_fd=None, flip_deadline=None, retry_deadline=None, mode='emulated KMS',
                           present=present, retry=lambda: None, service=lambda **_: False,
                           close=lambda: None, resume_flushes=lambda **_: None)


lv.linux_fbdev_create = display
lv.linux_fbdev_set_file = lambda *_: None
main.App.create_pointer = lambda self: QueuedPointer(lv, self.disp, 800, 480, self.wake_on_press,
                                                     path=RUN / 'input.fifo', grab=False)
main.App.create_display_pipeline = pipeline
main.App.backlight = main.App.reset_touch_axes = lambda *args: None
main.set_backlight = lambda *args: None
main.HERE = os.environ['KOBRA_DRY_APP_ASSETS']
main.ICONS = os.environ['KOBRA_DRY_ICONS']
if 'design' in sys.argv[2:]:
    import panel_design_app as design

    def fake_scanout(_app, name):
        target = design.ROOT / (name + '.bgra')
        if not target.is_file() and front:
            target.write_bytes(maps[front - 1][:])

    design.DesignApp.save_scanout = fake_scanout
    if 'install' not in sys.argv[2:]:
        signal.signal(signal.SIGTERM, main.stop_requested)
        Path(os.environ['KOBRA_APP_PID_PATH']).write_text(str(os.getpid()))
        app = design.build()
        if 'profile' in sys.argv[2:]:
            import cProfile
            import json

            profile = cProfile.Profile()
            profile_path = Path(os.environ['KOBRA_HOST_PROFILE'])
            begin = {}

            def start_profile(*_):
                begin.update(wall=time.monotonic(), thread=time.thread_time(), process=time.process_time())
                profile.enable()

            def end_profile(*_):
                profile.disable()
                elapsed = dict(wall=time.monotonic() - begin['wall'], thread=time.thread_time() - begin['thread'],
                               process=time.process_time() - begin['process'])
                profile.dump_stats(profile_path)
                profile_path.with_suffix('.json').write_text(json.dumps(elapsed))
                main.stop_requested()

            signal.signal(signal.SIGUSR1, start_profile)
            signal.signal(signal.SIGUSR2, end_profile)

        design.run(app)
elif 'probe' in sys.argv[2:]:
    source = tools / 'probe.py'
    code = source.read_text().replace("'http://127.0.0.1:7199'", repr(os.environ['KOBRA_MOONRAKER']), 1)
    exec(compile(code, str(source), 'exec'), {'__name__': '__main__', '__file__': str(source)})
else:
    signal.signal(signal.SIGTERM, main.stop_requested)
    Path(os.environ['KOBRA_APP_PID_PATH']).write_text(str(os.getpid()))
    app = main.App()
    (RUN / 'app.ready').touch()
    app.run()
