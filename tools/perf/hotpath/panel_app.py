"""Run one isolated panel arm and correlate app events with rp-based touches."""
import atexit
from collections import deque
import ctypes
import fcntl
import gc
import json
import os
from pathlib import Path
import signal
import struct
import sys
import threading
import time


RUN = Path('/tmp/hotpath')
FLASH = Path('/useremain/tmp/hotpath')
assert (Path('/tmp/panel.lock/owner').read_text().split()[0] == 'hotpath'
        and os.environ['KOBRA_MOONRAKER'] == 'http://127.0.0.1:7199')
assert Path.cwd().is_relative_to(FLASH)
sys.path.insert(0, str(Path.cwd()))
import main
import moon

moon.CACHE = str(FLASH / 'thumbnails')
main.App.keep_stock_paused = lambda self: None


def blocked(*_args, **_kwargs):
    raise RuntimeError('Action disabled in the hotpath fixture')


main.App.reboot = main.App.to_stock = main.App.delete_file = blocked
Path('/proc/self/oom_score_adj').write_text('250')
(RUN / 'app.pid').write_text(str(os.getpid()))
lv = main.lv
if hasattr(main, 'stop_requested'):
    signal.signal(signal.SIGTERM, main.stop_requested)
else:
    stop = False
    timer_handler = lv.timer_handler

    def stop_requested(*_):
        global stop
        stop = True

    def traced_timer_handler():
        if stop:
            raise SystemExit(0)
        return timer_handler()

    signal.signal(signal.SIGTERM, stop_requested)
    lv.timer_handler = traced_timer_handler

events = deque(maxlen=2048)
ui = threading.get_ident()


def note(name, value=None):
    events.append((time.monotonic_ns(), time.thread_time_ns(), threading.get_ident() == ui, name, value))


def gc_event(phase, info):
    note('gc-' + phase, info['generation'])


def instrument(owner, attr):
    original = getattr(owner, attr, None)
    if original is None:
        return

    def wrapped(*args, **kwargs):
        note(attr + '-start')
        try:
            return original(*args, **kwargs)
        finally:
            note(attr + '-end')

    setattr(owner, attr, wrapped)


gc.callbacks.append(gc_event)
atexit.register(lambda: (FLASH / (sys.argv[1] + '-trace.json')).write_text(json.dumps(list(events))))
for owner, names in ((main.App, ('_down', 'refresh_hidden')), (moon, ('_req', '_meta_3mf', '_meta_moonraker'))):
    for name in names:
        instrument(owner, name)
if hasattr(main, 'QueuedPointer'):
    from queued_pointer import INPUT_EVENT, TouchReports

    pointer_init = main.QueuedPointer.__init__
    feed = TouchReports.feed
    probe_path = FLASH / 'gil_probe.so'
    probe = ctypes.CDLL(str(probe_path)) if probe_path.exists() else None
    if probe is not None:
        probe.probe_setup.argtypes = [ctypes.c_size_t]
        for fn in (probe.probe_start, probe.probe_wait):
            fn.argtypes = [ctypes.c_uint]
            fn.restype = ctypes.c_uint64

        def save_gil():
            samples = [(probe.probe_start(i), probe.probe_wait(i)) for i in range(probe.probe_count())]
            (FLASH / (sys.argv[1] + '-gil.json')).write_text(json.dumps(samples))

        atexit.register(save_gil)

    def traced_init(pointer, *args, **kwargs):
        pointer_init(pointer, *args, **kwargs)
        fcntl.ioctl(pointer.fd, 0x400445A0, struct.pack('@i', time.CLOCK_MONOTONIC))  # EVIOCSCLOCKID
        if probe is not None:
            probe.probe_setup(int(lv.ffi.cast('uintptr_t', pointer.read_cb)))
            address = ctypes.cast(probe.probe_read, ctypes.c_void_p).value
            lv._lvgl.lv_indev_set_read_cb(pointer.indev._pointer, lv.ffi.cast('lv_indev_read_cb_t', address))

    def traced_feed(reports, raw):
        read_ns = time.monotonic_ns()
        for seconds, micros, kind, code, value in INPUT_EVENT.iter_unpack(raw):
            if (kind, code) == (3, 0x39) and value >= 0:
                kernel_ns = seconds * 1_000_000_000 + micros * 1000
                events.append((read_ns, time.thread_time_ns(), True, 'evdev-read', (kernel_ns, value)))
        return feed(reports, raw)

    main.QueuedPointer.__init__ = traced_init
    TouchReports.feed = traced_feed
    instrument(lv.indev, 'read')
    if hasattr(main, 'DisplayPipeline'):
        from kms_display import Display

        queue_flip = Display.queue
        wait_flip = Display.wait

        def traced_queue(display, fb_id):
            note('flip-submit', fb_id)
            value = queue_flip(display, fb_id)
            note('flip-submit-return', fb_id)
            return value

        def traced_wait(display):
            result = wait_flip(display)
            note('flip-event-read', result)
            return result

        Display.queue = traced_queue
        Display.wait = traced_wait
    try:
        from thumb_cache import PngDecoder
    except ImportError:
        pass
    else:
        instrument(PngDecoder, 'decode')
else:
    def grab(_):
        fds = [int(fd.name) for fd in Path('/proc/self/fd').iterdir()
               if os.path.realpath(fd) == '/dev/input/event0']
        if len(fds) != 1:
            raise RuntimeError(f'Expected one evdev descriptor, found {fds}')
        fcntl.ioctl(fds[0], 0x40044590, 1)

    lv.evdev_grab_device = grab

app = main.App()
for event in ('RENDER_START', 'RENDER_READY', 'FLUSH_START', 'FLUSH_FINISH'):
    if hasattr(lv.EVENT_CODE, event):
        app.disp.add_event_cb(lambda _, event=event: note(event), getattr(lv.EVENT_CODE, event), None)
warm_since = None


def ready(_):
    global warm_since
    if app.view == ('browse', 'home'):
        now = time.monotonic()
        if warm_since is None:
            warm_since = now
        elif now - warm_since >= 5:
            (RUN / 'ready').touch()
            timer.delete()


timer = lv.timer_create(ready, 100, None)
app.run()
