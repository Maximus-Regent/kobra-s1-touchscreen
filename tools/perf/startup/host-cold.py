#!/usr/bin/env python3
"""Run a fresh UI process against the perf-lab status replay and host LVGL."""
import argparse
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import json
import logging.handlers
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace


def noop(*_):
    pass


def measure(args, root):
    launched = time.monotonic()
    host_binding = os.environ.get('KOBRA_HOST_LVGL', Path.home() / 'design-host/pylv')
    sys.path[:0] = [str(host_binding), str(args.app),
                    str(Path(__file__).resolve().parent.parent / 'perf-lab')]
    from fixture import Replay

    fixture = Replay()
    if args.emulated_kms:
        fixture.files = []  # Isolate the first view and present from thumbnail job timing.
    phase = time.monotonic()
    lv = importlib.import_module('lvgl')
    print('LVGL import %.1fms' % ((time.monotonic() - phase) * 1000), flush=True)
    ffi, lib = lv.ffi, lv._lvgl
    pixels = ffi.new('uint8_t[]', 800 * 480 * 4)
    painted = []
    presented = []
    frame_states = []
    tick_started = time.monotonic()

    @ffi.callback('uint32_t(void)')
    def tick_now():
        return int((time.monotonic() - tick_started) * 1000)

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, area, ptr):
        painted.append(time.monotonic())
        lib.lv_display_flush_ready(display)

    def display():
        lib.lv_tick_set_cb(tick_now)
        disp = lv.display_create(800, 480)
        lib.lv_display_set_color_format(disp._pointer, 0x11)
        disp.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.FULL)
        disp.set_flush_cb(flush)
        return disp

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read_pointer(_device, data):
        data.state = 0

    def pointer(*_):
        device = lv.indev_create()
        device.set_type(lv.INDEV_TYPE.POINTER)
        device.set_read_cb(read_pointer)
        return device

    lv.linux_fbdev_create = display
    lv.linux_fbdev_set_file = lv.display.set_rotation = noop
    lv.evdev_create = pointer
    lv.evdev_grab_device = lv.evdev_set_calibration = noop
    source = Path(__file__).resolve().parents[2] / 'design/assets/src-fonts'
    (root / 'fonts').symlink_to(source)
    if args.proxy_delay is None:
        os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7199'
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

        class DelayedProxy(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                time.sleep(max(0, start + args.proxy_delay - time.monotonic()))
                try:
                    if self.path == '/websocket':
                        from fakemoon_ws import FakeSocket
                        FakeSocket(self, None, dict, replay=fixture.status).serve()
                        return
                    body = json.dumps(fixture.request(self.path)).encode()
                    self.send_response(200)
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # The startup HTTP request can expire before the proxy responds.

        proxy = ThreadingHTTPServer(('127.0.0.1', 0), DelayedProxy)
        os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:%d' % proxy.server_port
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
    if args.splash:
        os.environ['KOBRA_SPLASH_SHOWN'] = '1'
    if args.boot_player:
        stage = root / 'stage'
        receipt = root / 'handoff'
        stage.write_text('starting\n')
        os.environ.update(KOBRA_BOOT_STAGE=str(stage), KOBRA_BOOT_HANDOFF=str(receipt))
        locked = threading.Event()

        def player():
            with (root / 'stage.lock').open('w') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                locked.set()
                while stage.read_text() != 'handoff\n':
                    time.sleep(.005)
                receipt.write_text('v1 17 1000 test-pack test-digest\n')

        threading.Thread(target=player, daemon=True).start()
        assert locked.wait(timeout=1)

    real_handler = logging.handlers.RotatingFileHandler
    logging.handlers.RotatingFileHandler = lambda path, *a, **kw: real_handler(root / 'app.log', *a, **kw)
    start = time.monotonic()
    main = importlib.import_module('main')
    logging.handlers.RotatingFileHandler = real_handler
    print('App imports %.1fms' % ((time.monotonic() - start) * 1000), flush=True)
    moon = importlib.import_module('moon')
    moon.GCODES = root / 'gcodes'
    moon.CACHE = root / 'cache'
    main.HERE = str(root)
    main.ICONS = str(source / 'MaterialIcons-Regular.ttf')
    main.App.backlight = main.App.keep_stock_paused = noop
    main.App.reset_touch_axes = staticmethod(noop)
    if hasattr(main.App, 'create_pointer'):
        reader, writer = os.pipe()
        main.App.create_pointer = lambda app: SimpleNamespace(
            indev=pointer(), fd=reader, error=None, reports=SimpleNamespace(queue=()),
            close=lambda: (os.close(reader), os.close(writer)))
    moon.Moon._poll_net = noop
    if args.emulated_kms:
        class EmulatedDisplay:
            mode = 'emulated KMS'
            drm_fd = flip_deadline = service_deadline = retry_deadline = scanout = None
            retry = close = noop

            def service(self):
                self.present()

            def __init__(self, *_args, **_kwargs):
                self.last_frame = 0

            def present(self, **_kwargs):
                if len(painted) > self.last_frame:
                    self.last_frame = len(painted)
                    presented.append(time.monotonic())
                    if args.proxy_delay is not None:
                        offset = (30 * 800 + 129) * 4
                        dot = int.from_bytes(ffi.buffer(pixels)[offset:offset + 3], 'little')
                        state = (app.view[1], dot, app.cache.get('tb_n'), app.cache.get('tb_b'), app.guard())
                        if not frame_states or state != frame_states[-1][1:]:
                            frame_states.append((presented[-1] - start, *state))
                    return presented[-1]

        main.DisplayPipeline = EmulatedDisplay
        claim = main.finish_boot_player

        def trace_claim():
            stamp = time.monotonic()
            result = claim()
            print('Boot player claim %.1fms' % ((time.monotonic() - stamp) * 1000), flush=True)
            return result

        main.finish_boot_player = trace_claim
    moon.Moon._read_net = noop
    if args.proxy_delay is None and hasattr(moon.Moon, '_subscribe'):
        moon.WebSocket.connect = lambda _base: SimpleNamespace(close=noop)

        def subscription(client, _socket):
            time.sleep(args.latency)
            status = dict(fixture.status(), online=True)
            client.last_online = status
            client._publish_state(status)
            client._schedule_refresh('light', 'files')
            threading.Event().wait(15)

        moon.Moon._subscription_session = subscription

    def request(path, *a, **kw):
        if path.startswith('/printer/objects/query'):
            time.sleep(args.latency)
        return fixture.request(path, *a, **kw)

    if args.proxy_delay is None:
        moon._req = request
    start = time.monotonic()
    app = main.App.__new__(main.App)
    app.__init__()
    built = time.monotonic()
    initial = app.view
    print('App constructor %.1fms initial=%s' % ((time.monotonic() - start) * 1000, initial), flush=True)
    if args.proxy_delay is not None:
        timer = lv.timer_create(main.stop_requested, int((args.proxy_delay + 2) * 1000), None)
        try:
            app.run()
        finally:
            timer.delete()
            proxy.shutdown()
            proxy.server_close()
            print('Presented views', json.dumps(frame_states), flush=True)
            print((root / 'app.log').read_text(), end='')
        return
    timer_handler = lv.timer_handler

    class PaintedHome(Exception):
        pass

    def observe():
        frames = len(painted)
        result = timer_handler()
        if len(painted) > frames and app.view == ('browse', 'home') and app.current is app.screens[app.view]:
            raise PaintedHome
        if time.monotonic() - start > 5:
            raise RuntimeError('Home failed to render')
        return result

    lv.timer_handler = observe
    try:
        if painted and initial == ('browse', 'home'):
            if hasattr(app, 'pointer'):
                app.pointer.close()
            raise PaintedHome
        app.run()
    except PaintedHome:
        print('App to first flush %.1fms; app to Home flush %.1fms; frames %d' %
              ((painted[0] - start) * 1000, (painted[-1] - start) * 1000, len(painted)), flush=True)
        if painted[0] >= built:
            print('Initial view built to first flush %.1fms' % ((painted[0] - built) * 1000), flush=True)
        buffer = ffi.buffer(pixels)
        probe = [(18, 40), (129, 30), (751, 360)]
        offsets = [(y * 800 + x) * 4 for x, y in probe]
        print('Home probe:', [hex(int.from_bytes(buffer[offset:offset + 3], 'little')) for offset in offsets])
        if args.emulated_kms:
            assert presented
            print('Probe entry to first emulated KMS present %.1fms' % ((presented[0] - launched) * 1000))
    finally:
        if (root / 'app.log').exists():
            print((root / 'app.log').read_text(), end='')


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('app', type=lambda path: Path(path).resolve())
parser.add_argument('--splash', action='store_true')
parser.add_argument('--boot-player', action='store_true', help='exercise the player lock and handoff')
parser.add_argument('--emulated-kms', action='store_true', help='record present after host framebuffer flushes')
parser.add_argument('--latency', type=float, default=.1, help='fixture status latency in seconds')
parser.add_argument('--proxy-delay', type=float, help='run real HTTP and websocket paths against a slow local proxy')
with tempfile.TemporaryDirectory(prefix='startup-cold-') as scratch:
    args = parser.parse_args()
    if args.proxy_delay is not None and not args.emulated_kms:
        parser.error('--proxy-delay requires --emulated-kms')
    measure(args, Path(scratch))
