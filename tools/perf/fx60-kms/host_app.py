"""Exercise the real app on host LVGL with synthetic vblanks and Moonraker."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
from threading import Thread
import time
from types import SimpleNamespace

from PIL import Image

ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT = 800, 480
BYTES = WIDTH * HEIGHT * 4
PERIOD = 13_120_000


class FakeMoonraker(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        result = {
            '/printer/objects/query': {'status': {'webhooks': {'state': 'ready'},
                                                  'print_stats': {'state': 'standby'}}},
            '/machine/device_power/devices': {'devices': []},
            '/server/files/list': [],
            '/server/history/list': {'jobs': []},
        }.get(path, {})
        self.reply(result)

    def do_POST(self):
        self.reply({})

    do_DELETE = do_POST

    def reply(self, result):
        data = json.dumps({'result': result}).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class EmulatedKms:
    caps = {'monotonic': 1}
    original = SimpleNamespace(mode=SimpleNamespace(htotal=820, vtotal=500, clock=31250))

    def __init__(self):
        self.pages = []
        self.pending = None
        self.selected = None

    @staticmethod
    def sequence():
        seq = time.monotonic_ns() // PERIOD
        return seq & 0xffffffff, seq * PERIOD

    def create_page(self, width=WIDTH, height=HEIGHT):
        page = SimpleNamespace(fb=len(self.pages) + 1, pitch=width * 4, pixels=bytearray(width * height * 4))
        self.pages.append(page)
        return page

    def create_buffer(self):
        p = self.create_page()
        return p.fb, p.pitch, p.pixels

    def queue(self, fb_id):
        self.pan(self.pages[fb_id - 1], 0)

    def legacy_flip(self, page):
        self.pan(page, 0)

    def pan(self, page, x, *, test=False):
        if not test:
            assert self.pending is None
            self.pending = page, x, self.sequence()[1] + PERIOD

    def event(self, timeout=0):
        if self.pending is None:
            return None
        page, x, stamp = self.pending
        remaining = (stamp - time.monotonic_ns()) / 1e9
        if remaining > timeout:
            return None
        if remaining > 0:
            time.sleep(remaining)
        self.selected = page, x
        self.pending = None
        return (stamp // PERIOD) & 0xffffffff, stamp

    def wait(self):
        return self.event(.25)[1]

    def save(self, path):
        page, x = self.selected
        viewport = b''.join(page.pixels[y * page.pitch + x * 4:y * page.pitch + (x + WIDTH) * 4]
                            for y in range(HEIGHT))
        Image.frombytes('RGB', (WIDTH, HEIGHT), viewport, 'raw', 'BGRX').transpose(
            Image.Transpose.ROTATE_180).save(path)


def test_app(mode):
    server = ThreadingHTTPServer(('127.0.0.1', 0), FakeMoonraker)
    Thread(target=server.serve_forever, daemon=True).start()
    os.environ['KOBRA_MOONRAKER'] = f'http://127.0.0.1:{server.server_port}'
    os.environ['KOBRA_KMS_MOTION'] = mode
    sys.path[:0] = ['/home/z/design-host/pylv', str(ROOT / 'build/headless'), str(ROOT)]
    import lvgl as lv
    import kms_display
    import kms_motion
    import main
    kms_display.Display = EmulatedKms
    renderer = kms_motion.Pixels(ROOT / 'build/kms_pixels-host.so')
    kms_motion.Pixels = lambda: renderer
    ffi, native = lv.ffi, lv._lvgl
    drive = SimpleNamespace(x=0, y=0, down=False)
    fb = ffi.new('uint8_t[]', BYTES)

    @ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
    def read_touch(indev, data):
        data.point.x, data.point.y, data.state = drive.x, drive.y, int(drive.down)

    def display():
        disp = lv.display_create(WIDTH, HEIGHT)
        native.lv_display_set_color_format(disp._pointer, lv.COLOR_FORMAT.XRGB8888.value)
        disp.set_buffers(fb, None, BYTES, lv.DISPLAY_RENDER_MODE.FULL)
        return disp

    def touch(kind, path):
        indev = lv.indev_create()
        indev.set_type(kind)
        indev.set_read_cb(read_touch)
        return indev

    class HostPipeline:
        def __init__(self, lv, disp, width, height):
            self.scanout = kms_display.Scanout(ffi, bytearray(BYTES))

            def rotate(src, dest, w, h, stride, pitch):
                native.lv_draw_sw_rotate(src, dest, w, h, stride, pitch,
                                         lv.DISPLAY_ROTATION._180.value, lv.COLOR_FORMAT.XRGB8888.value)

            @ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
            def flush(d, a, pixels):
                try:
                    assert (a.x1, a.y1, a.x2, a.y2) == (0, 0, WIDTH - 1, HEIGHT - 1)
                    self.scanout.write(rotate, pixels, 0, WIDTH, HEIGHT, WIDTH * 4, True)
                finally:
                    native.lv_display_flush_ready(d)

            self.flush = flush
            disp.set_flush_cb(flush)

        def present(self):
            self.scanout.settle()

    lv.linux_fbdev_create = display
    lv.linux_fbdev_set_file = lambda *args: None
    lv.display.set_rotation = lambda *args: None
    lv.evdev_create = touch
    lv.evdev_grab_device = lambda *args: None
    lv.evdev_set_calibration = lambda *args: None
    main.DisplayPipeline = HostPipeline
    main.HERE = str(ROOT / 'build/headless')
    main.ICONS = str(ROOT / '../../design/assets/src-fonts/MaterialIcons-Regular.ttf')
    main.App.reset_touch_axes = staticmethod(lambda: None)
    main.App.backlight = lambda *args: None
    main.App.keep_stock_paused = lambda *args: None
    app = main.App()
    assert app.motion
    device = app.display_pipeline.scanout.device
    evidence = ROOT / 'evidence/headless'
    evidence.mkdir(exist_ok=True)
    previous = time.monotonic_ns()

    def pump(seconds):
        nonlocal previous
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            now = time.monotonic_ns()
            elapsed = (now - previous) // 1_000_000
            if elapsed:
                lv.tick_inc(elapsed)
                previous += elapsed * 1_000_000
            lv.timer_handler()
            if app._wake_pending:
                app._wake_pending = False
                app.show_bright_frame()
            app.motion.update(lambda: lv.refr_now(app.disp))
            time.sleep(.002)

    def tap(y):
        drive.x, drive.y, drive.down = 50, y, True
        pump(.045)
        drive.down = False
        pump(.018)

    pump(1)
    assert app.view == ('browse', 'home'), app.view
    tap(125)
    pump(.035)
    assert app.view == ('browse', 'filament') and app.motion.ready
    device.save(evidence / f'{mode}-during.png')
    tap(45)
    pump(.36)
    assert app.view == ('browse', 'home') and app.motion.transition is None
    tap(125)
    pump(.36)
    assert app.view == ('browse', 'filament') and app.motion.transition is None
    app.display_pipeline.present()
    device.save(evidence / f'{mode}-filament.png')
    server.shutdown()
    print(f'{mode} app navigation, interruption and subsequent input passed (emulated vblanks)')


if __name__ == '__main__':
    test_app(sys.argv[1])
