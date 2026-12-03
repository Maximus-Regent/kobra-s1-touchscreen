"""Reviewer copy of scratch/design/host/sim.py: isolated port/paths + introspection commands.

usage: sim2.py SCRIPT OUTDIR APPDIR
lines: wait S | tap X Y | hold X Y S | press X Y | release | shot NAME | fake JSON | py CODE | check EXPR | echo EXPR
"""
import json
import os
import resource
import sys
import time
import traceback

H = '/home/z/design-host'
RR = '/tmp/review-render'
APP = sys.argv[3]
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, H + '/pylv')
sys.path.insert(1, APP)
os.environ['KOBRA_MOONRAKER'] = 'http://127.0.0.1:7299'
os.environ.setdefault('KOBRA_DIM_AFTER', '900')
os.environ['TZ'] = 'EST5EDT,M3.2.0,M11.1.0'
time.tzset()

import lvgl as lv          # noqa: E402
from PIL import Image      # noqa: E402

ffi, C = lv.ffi, lv._lvgl
FB = ffi.new('uint8_t[]', 800 * 480 * 4)
touch = {'x': 0, 'y': 0, 'down': False}
FLUSHED = [0]


@ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
def _flush(d, a, p):
    FLUSHED[0] += 1
    C.lv_display_flush_ready(d)


@ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
def _read(i, data):
    data.point.x = touch['x']
    data.point.y = touch['y']
    data.state = 1 if touch['down'] else 0


def fake_fbdev():
    d = lv.display_create(800, 480)
    C.lv_display_set_color_format(d._pointer, 0x11)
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
lv.display.set_rotation = lambda self, r: None
lv.evdev_create = fake_evdev
lv.evdev_grab_device = lambda *a: None
lv.evdev_set_calibration = lambda *a: None

import moon               # noqa: E402
import main as M          # noqa: E402
moon.GCODES = RR + '/gcodes'
M.HERE = RR + '/run'
M.ICONS = '/home/z/kobra/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf'
M.CJK = H + '/NotoSansHans-Medium.otf'
M.App.reset_touch_axes = staticmethod(lambda: None)
BACKLIGHT = []
M.App.backlight = lambda self, v: BACKLIGHT.append(v)
M.App.reboot = lambda self, force=False: M.log.info('sim: reboot ignored')
M.App.to_stock = lambda self, force=False: M.log.info('sim: to_stock ignored')
M.App.keep_stock_paused = lambda self: None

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
    print('shot', name, flush=True)


def rss():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmRSS'):
                return int(line.split()[1])


def nobj():
    return len(getattr(lv, '_objects', {}))


def ncb():
    return len(lv.obj._callbacks) + len(lv.label._callbacks) + len(getattr(lv, '_callbacks', {}))


def view():
    return getattr(app, 'view', None)


def labels(root=None):
    """All label texts under the active screen (or root)."""
    out = []
    root = root or lv.screen_active()

    def walk(o):
        for i in range(o.get_child_count()):
            c = o.get_child(i)
            if C.lv_obj_has_flag(c._pointer, 1) or C.lv_obj_has_flag(o._pointer, 1):   # HIDDEN
                continue
            if isinstance(lv._objects.get(c._pointer), lv.label):
                out.append(ffi.string(C.lv_label_get_text(c._pointer)).decode('utf-8', 'replace'))
            walk(c)
    walk(root)
    return out


def has(s):
    return any(s in t for t in labels())


G = dict(app=app, M=M, lv=lv, moon=moon, pump=pump, rss=rss, nobj=nobj, ncb=ncb, view=view, labels=labels, has=has,
         time=time, os=os, touch=touch, BACKLIGHT=BACKLIGHT, FLUSHED=FLUSHED, C=C, ffi=ffi, json=json)
FAILS = []
pump(1.0)
for n, line in enumerate(open(sys.argv[1]), 1):
    a = line.strip().split(None, 1)
    if not a or a[0].startswith('#'):
        continue
    cmd, rest = a[0], (a[1] if len(a) > 1 else '')
    try:
        if cmd == 'wait':
            pump(float(rest))
        elif cmd in ('tap', 'hold'):
            p = rest.split()
            touch.update(x=int(p[0]), y=int(p[1]), down=True)
            pump(float(p[2]) if cmd == 'hold' else 0.1)
            touch['down'] = False
            pump(0.15)
        elif cmd == 'press':
            p = rest.split()
            touch.update(x=int(p[0]), y=int(p[1]), down=True)
        elif cmd == 'release':
            touch['down'] = False
        elif cmd == 'shot':
            shot(rest)
        elif cmd == 'fake':
            with open(RR + '/fake.json', 'w') as f:
                f.write(rest)
        elif cmd == 'py':
            exec(rest, G)
        elif cmd == 'echo':
            print('echo', rest, '=>', eval(rest, G), flush=True)
        elif cmd == 'check':
            ok = eval(rest, G)
            print(('PASS' if ok else 'FAIL'), 'L%d' % n, rest, flush=True)
            if not ok:
                FAILS.append(n)
                print('   view=%r labels=%r' % (view(), labels()[:40]), flush=True)
        else:
            raise SystemExit('bad line: ' + line)
    except Exception:
        print('ERROR L%d %s\n%s' % (n, line.strip(), traceback.format_exc()), flush=True)
        FAILS.append(n)
print('DONE fails=%s rss=%s objs=%s' % (FAILS, rss(), nobj()), flush=True)
os._exit(0)
