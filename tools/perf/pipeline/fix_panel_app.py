"""Instrument an isolated baseline or candidate UI on the locked panel."""
import atexit
import gc
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import threading
import time


RUN = Path('/tmp/pipeline')
APP = Path(sys.argv[1]).resolve()
TRACE = Path(sys.argv[2]).resolve()
assert APP.is_relative_to('/useremain/tmp/pipeline')
assert TRACE.is_relative_to('/useremain/tmp/pipeline')
assert os.environ.get('KOBRA_MOONRAKER') == 'http://127.0.0.1:7199'
assert Path('/tmp/panel.lock/owner').read_text().split()[0] == 'pipeline'

spec = importlib.util.spec_from_file_location('panel_app', APP / 'main.py')
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)
lv = app_module.lv
sys.modules['moon'].CACHE = '/useremain/tmp/pipeline/thumbnails'
app_module.App.keep_stock_paused = lambda self: None


def blocked(*_args, **_kwargs):
    raise RuntimeError('Printer actions disabled in the panel fixture')


app_module.App.reboot = app_module.App.to_stock = app_module.App.delete_file = blocked
Path('/proc/self/oom_score_adj').write_text('250')
(RUN / 'app.pid').write_text(str(os.getpid()))
if hasattr(app_module, 'stop_requested'):
    signal.signal(signal.SIGTERM, app_module.stop_requested)
else:
    stop = False
    timer_handler = lv.timer_handler

    def stop_requested(*_):
        global stop
        stop = True

    def handle_timers():
        if stop:
            sys.exit(0)
        return timer_handler()

    signal.signal(signal.SIGTERM, stop_requested)
    lv.timer_handler = handle_timers

events = []
ident = threading.get_ident()


def note(label, value=None):
    events.append((time.monotonic_ns(), time.thread_time_ns(), label, value))


def collect(phase, info):
    if threading.get_ident() == ident:
        note('gc-' + phase, info['generation'])


def save_trace():
    with TRACE.open('w') as file:
        json.dump(events, file)


gc.callbacks.append(collect)
atexit.register(save_trace)

if hasattr(app_module, 'QueuedPointer'):
    from kms_display import Display
    from thumb_cache import PngDecoder, ThumbnailCache

    def instrument(cls, method):
        original = getattr(cls, method)

        def trace(*args, **kwargs):
            note(method + '-start')
            result = None
            try:
                result = original(*args, **kwargs)
                return result
            finally:
                note(method + '-end', result if method == 'wait' else None)

        setattr(cls, method, trace)

    instrument(Display, 'queue')
    instrument(Display, 'wait')
    instrument(ThumbnailCache, '_publish')
    instrument(PngDecoder, 'decode')
else:
    # The baseline wrapper returns void on grab errors. Enforce success before
    # permitting the harness to inject any touches.
    import fcntl

    def grab(_):
        fds = [int(fd.name) for fd in Path('/proc/self/fd').iterdir()
               if fd.is_symlink() and os.path.realpath(fd) == '/dev/input/event0']
        if len(fds) != 1:
            raise RuntimeError(f'Expected one evdev descriptor, found {fds}')
        fcntl.ioctl(fds[0], 0x40044590, 1)

    lv.evdev_grab_device = grab

app = app_module.App()
probe = app_module.box(lv.layer_top(), 435, 210, 120, 76, bg=0x334455)
clicks = 0


def clicked():
    global clicks
    clicks += 1
    note('clicked', clicks)


app_module.tap(probe, clicked, 0x86aaca)
probe.add_event_cb(lambda _: note('pressed'), lv.EVENT_CODE.PRESSED, None)
probe.add_event_cb(lambda _: note('released'), lv.EVENT_CODE.RELEASED, None)
for name in ('RENDER_START', 'RENDER_READY', 'FLUSH_START', 'FLUSH_FINISH'):
    if hasattr(lv.EVENT_CODE, name):
        app.disp.add_event_cb(lambda _, name=name: note(name), getattr(lv.EVENT_CODE, name), None)

warm_since = None


def requests(_):
    global warm_since
    now = time.monotonic()
    if app.view == ('browse', 'home'):
        if warm_since is None:
            warm_since = now
        elif now - warm_since >= 3 and not (RUN / 'ready').exists():
            pipeline = getattr(app, 'display_pipeline', None)
            (RUN / 'ready').write_text(pipeline.mode if pipeline is not None else 'fbdev')
    request = RUN / 'request'
    if not request.is_file():
        return
    command, *args = request.read_text().split()
    request.unlink()
    if command == 'stall':
        start = time.monotonic_ns()
        (RUN / 'stall-start').write_text(str(start))
        note('stall-start', int(args[0]))
        time.sleep(int(args[0]) / 1000)
        note('stall-end', int(args[0]))
    elif command == 'count':
        (RUN / 'count').write_text(str(clicks))
    elif command == 'dim':
        app.dim()
        (RUN / 'dimmed').touch()
    elif command == 'hard-exit':
        app.hard_exit(3)
    elif command == 'pace':
        cursor = len(events)
        started = time.monotonic_ns()

        def invalidate(timer):
            if time.monotonic_ns() - started >= 2_000_000_000:
                stamps = [value for _, _, label, value in events[cursor:]
                          if label == 'wait-end' and value is not None]
                (RUN / 'pace').write_text(json.dumps(stamps))
                timer.delete()
            else:
                probe.invalidate()

        lv.timer_create(invalidate, 13, None)


lv.timer_create(requests, 100, None)
app.run()
