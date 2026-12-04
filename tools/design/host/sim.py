"""Headless renderer for the design prototype.

Runs scratch/design/app/main.py unchanged on a host (x86-64) build of the printer's exact LVGL (same Rinkhals
commit and lv_conf.h; vector graphics off) through the stock Python binding, against a local fake Moonraker that
reads the real printer through an ssh tunnel and swallows every POST. Writes 800x480 PNG screenshots.

usage: sim.py SCRIPT OUTDIR [APPDIR]
script lines:  wait S | tap X Y | hold X Y S | shot NAME | fake JSON | # comment
"""
import json
from importlib import import_module
import os
import sys
import time

H = '/home/z/design-host'
APP = sys.argv[3] if len(sys.argv) > 3 else '/home/z/kobra/scratch/design/app'
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, H + '/pylv')
sys.path.insert(1, APP)
os.environ.setdefault('KOBRA_MOONRAKER', 'http://127.0.0.1:7199')
os.environ.setdefault('KOBRA_CACHE', H + '/cache')
os.environ.setdefault('KOBRA_DIM_AFTER', '900')
os.environ['TZ'] = 'EST5EDT,M3.2.0,M11.1.0'
time.tzset()

import lvgl as lv          # noqa: E402
from PIL import Image      # noqa: E402

ffi, C = lv.ffi, lv._lvgl
FB = ffi.new('uint8_t[]', 800 * 480 * 4)
touch = {'x': 0, 'y': 0, 'down': False}


@ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
def _flush(d, a, p):
    C.lv_display_flush_ready(d)


@ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
def _read(i, data):
    data.point.x = touch['x']
    data.point.y = touch['y']
    data.state = 1 if touch['down'] else 0


def fake_fbdev():
    d = lv.display_create(800, 480)
    C.lv_display_set_color_format(d._pointer, 0x11)        # XRGB8888, as the printer's fbdev sets it
    d.set_buffers(FB, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
    d.set_flush_cb(_flush)
    return d


def fake_evdev(kind, path):
    i = lv.indev_create()
    i.set_type(lv.INDEV_TYPE.POINTER)
    i.set_read_cb(_read)
    return i


lv.linux_fbdev_create = fake_fbdev
lv.linux_fbdev_set_file = lambda *a: None
lv.display.set_rotation = lambda self, r: None             # the panel is mounted upside down; the host isn't
lv.evdev_create = fake_evdev
lv.evdev_grab_device = lambda *a: None
lv.evdev_set_calibration = lambda *a: None

import moon               # noqa: E402
import main as M          # noqa: E402
moon.GCODES = H + '/gcodes'
M.HERE = H + '/run'       # assets/ (symlinks)
if hasattr(M, 'ui_type'):  # Older app checkouts loaded fonts in main.py.
    M.ui_type.HERE = M.HERE
M.App.reset_touch_axes = staticmethod(lambda: None)
M.App.backlight = lambda self, v: None
M.App.reboot = lambda self, force=False: M.log.info('sim: reboot ignored')
M.App.to_stock = lambda self, force=False: M.log.info('sim: to_stock ignored')
M.App.keep_stock_paused = lambda self: None
if os.environ.get('KOBRA_CAPTURE_DIR'):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../tools'))
    capture_round = os.environ.get('KOBRA_CAPTURE_ROUND', 'r3')
    fixture = import_module(os.environ.get('KOBRA_CAPTURE_FIXTURE', capture_round) + '_fixture')
    fixture.install(M, moon)
    if capture_round in ('r5', 'r51'):
        import r5_checks
        intended = r5_checks.install(lv)

app = M.App()
last = [time.monotonic()]


def pump(sec):
    end = time.monotonic() + sec
    while True:
        now = time.monotonic()
        lv.tick_inc(int((now - last[0]) * 1000))
        last[0] = now
        lv.timer_handler()
        if now >= end:
            break
        time.sleep(0.01)


def shot(name):
    pump(0.05)
    C.lv_refr_now(ffi.NULL)
    im = Image.frombuffer('RGB', (800, 480), bytes(ffi.buffer(FB)), 'raw', 'BGRX', 0, 1)
    im.save(os.path.join(OUT, name + '.png'))
    if os.environ.get('KOBRA_CAPTURE_DIR'):
        failure = fixture.verify_frame(app, lv, name)
        if failure:
            raise AssertionError(name + ' ' + failure)
        if capture_round in ('r5', 'r51'):
            r5_checks.verify_layout(app, lv, im, name, intended)
    print('shot', name, flush=True)


def framebuffer():
    C.lv_refr_now(ffi.NULL)
    return bytes(ffi.buffer(FB))


def fake(js):
    if os.environ.get('KOBRA_CAPTURE_DIR'):
        pending = fixture.CONFIG.with_suffix('.next')
        pending.write_text(js)
        pending.replace(fixture.CONFIG)
    else:
        with open(H + '/fake.json', 'w') as f:
            f.write(js)


if os.environ.get('KOBRA_CAPTURE_DIR'):
    shot(capture_round + '-01-first-frame')
pump(1.0)
for line in open(sys.argv[1]):
    a = line.strip().split(None, 1)
    if not a or a[0].startswith('#'):
        continue
    cmd, rest = a[0], (a[1] if len(a) > 1 else '')
    if cmd == 'wait':
        pump(float(rest))
    elif cmd in ('tap', 'hold'):
        p = rest.split()
        touch.update(x=int(p[0]), y=int(p[1]), down=True)
        pump(float(p[2]) if cmd == 'hold' else 0.1)
        touch['down'] = False
        pump(0.15)
    elif cmd == 'tap_expected':
        x, y, name = rest.split()
        for _ in range(3):
            touch.update(x=int(x), y=int(y), down=True)
            pump(.16)
            touch['down'] = False
            pump(.95)
            failure = fixture.verify_frame(app, lv, name)
            if not failure:
                break
        else:
            raise AssertionError(name + ' ' + failure)
    elif cmd == 'press':
        p = rest.split()
        touch.update(x=int(p[0]), y=int(p[1]), down=True)
    elif cmd == 'release':
        touch['down'] = False
    elif cmd == 'mark_time':
        marked_at = time.monotonic()
    elif cmd == 'wait_until':
        pump(max(0, float(rest) - (time.monotonic() - marked_at)))
    elif cmd in ('remember_posts', 'assert_no_posts'):
        path = fixture.ROOT / 'posts.log'
        posts = path.read_bytes() if path.exists() else b''
        if cmd == 'remember_posts':
            remembered_posts = posts
        else:
            assert posts == remembered_posts, 'a disabled jog sent a command'
    elif cmd == 'shot':
        shot(rest)
    elif cmd in ('capture_hold', 'wake'):
        x, y, name = rest.split()
        touch.update(x=int(x), y=int(y), down=True)
        pump(0.42 if cmd == 'capture_hold' else 0.14)
        if cmd == 'capture_hold':
            shot(name)
        touch['down'] = False
        pump(0.15)
        if cmd == 'wake':
            shot(name)
    elif cmd == 'fake':
        fake(rest)
    elif cmd == 'remember_frame':
        remembered = framebuffer()
    elif cmd == 'assert_frozen':
        assert app.overlay is not None and framebuffer() == remembered, 'underlying frame changed behind dialog'
        print('verified frozen dialog background', flush=True)
    else:
        raise SystemExit('bad line: ' + line)
