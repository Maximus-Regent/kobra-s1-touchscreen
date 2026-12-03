"""Walkthrough driver: a private copy of the L17.7-ART-r4.1 app on host LVGL against the isolated fake printer.

usage: walk.py JOURNEY OUTDIR APPDIR        (journeys live in journeys.py)
Display/input shims follow scratch/design/host/sim.py and scratch/integ/check-panel-l8-render.py.
"""
import logging
import logging.handlers
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path('/home/z/kobra/scratch/review/fable-walk2/harness')
JOURNEY, OUT, APP = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
WORK = Path(os.environ['WALK_WORK'])
H = '/home/z/design-host'
(WORK / 'cache').mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, H + '/pylv')
sys.path.insert(1, APP)
sys.path.insert(2, str(HERE))

import fakeprinter  # noqa: E402

printer = fakeprinter.Printer()
import journeys  # noqa: E402

journeys.PRE.get(JOURNEY, lambda p: None)(printer)   # printer state before the app boots
server = fakeprinter.serve(printer)
os.environ.update(KOBRA_MOONRAKER='http://127.0.0.1:%d' % server.server_port, KOBRA_CACHE=str(WORK / 'cache'),
                  KOBRA_LVGL_STOCK='1', KOBRA_HERO_DISPLAY_LIB='/home/z/kobra/scratch/integ/evidence/art-r41/libhero_display-host.so',
                  KOBRA_HERO_TINT_WORKER=os.environ.get('KOBRA_HERO_TINT_WORKER', '0'), KOBRA_ADAPTIVE_RAM=os.environ.get('KOBRA_ADAPTIVE_RAM', '0'), KOBRA_DIM_AFTER=os.environ.get('KOBRA_DIM_AFTER', '9000'),
                  KOBRA_CJK_FONT=H + '/NotoSansHans-Medium.otf', TZ='EST5EDT,M3.2.0,M11.1.0')
time.tzset()

for _k in ('KOBRA_CAPTURE_DIR', 'KOBRA_BOOT_STAGE', 'KOBRA_BOOT_HANDOFF', 'KOBRA_HERO_INTRO', 'KOBRA_TAB'):
    os.environ.pop(_k, None)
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
    C.lv_display_set_color_format(d._pointer, 0x11)
    d.set_buffers(FB, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
    d.set_flush_cb(_flush)
    return d


def fake_pointer(app):
    i = lv.indev_create()
    i.set_type(lv.INDEV_TYPE.POINTER)
    i.set_read_cb(_read)
    return SimpleNamespace(indev=i, reports=SimpleNamespace(queue=[]), fd=None, error=None, close=lambda: None)


lv.linux_fbdev_create = fake_fbdev
lv.linux_fbdev_set_file = lambda *a: None
lv.display.set_rotation = lambda self, r: None

handler = logging.FileHandler(str(WORK / ('app-%s.log' % JOURNEY)), mode='w')
with patch.object(logging.handlers, 'RotatingFileHandler', return_value=handler):
    import moon               # noqa: E402
    import main as M          # noqa: E402

moon.GCODES = str(WORK / 'gcodes')
moon.CACHE = str(WORK / 'cache')
M.ICONS = '/home/z/kobra/scratch/design/assets/src-fonts/MaterialIcons-Regular.ttf'
NET = {'ssid': 'HomeWiFi', 'ip': '192.168.1.42', 'signal': -51}


class WalkMoon(moon.Moon):
    def _read_net(self):
        net = dict(NET)
        if self.net != net:
            self.net = net
            self.notify()


M.Moon = WalkMoon
_ThumbnailCache = M.ThumbnailCache


def _thumbnail_cache(*a, **k):
    cache = _ThumbnailCache(*a, **k)
    cache.pixel_directory = str(WORK / "cache" / "thumbnail-pixels")   # never write inside the frozen app tree
    return cache


M.ThumbnailCache = _thumbnail_cache
actions = []
M.App.reset_touch_axes = staticmethod(lambda: None)
M.App.backlight = lambda self, v: None
M.App.keep_stock_paused = lambda self: None
M.App.create_pointer = fake_pointer
M.App.create_display_pipeline = lambda self: None
M.App.reboot = lambda self, force=False: actions.append('APP: reboot(force=%s) printing=%s' % (force, self.printing()))
M.App.to_stock = lambda self, force=False: actions.append('APP: to_stock(force=%s) printing=%s' % (force, self.printing()))
M.App.hard_exit = lambda self, code: actions.append('APP: hard_exit(%s) = restart screen' % code)

app = M.App()
last = [time.monotonic()]
step = [0]
LOG = open(OUT / ('log-%s.txt' % JOURNEY), 'w', encoding='utf-8')


def say(*parts):
    line = ' '.join(str(p) for p in parts)
    print(line, flush=True)
    LOG.write(line + '\n')
    LOG.flush()


def pump(sec):
    end = time.monotonic() + sec
    while True:
        now = time.monotonic()
        lv.tick_inc(int((now - last[0]) * 1000))
        last[0] = now
        snapshots = getattr(app, 'snapshots', None)
        if snapshots is not None:
            snapshots.advance()
        if app._wake_pending:
            app._wake_pending = False
            app.show_bright_frame()
        lv.timer_handler()
        if app.ui_wake.wait(None, None, 0):
            app.ui_wake.drain()
            app.request_update()
        if now >= end:
            break
        time.sleep(0.008)


def visible(obj, out, kind=lv.label):
    if obj.has_flag(lv.OBJ_FLAG.HIDDEN):
        return out
    if isinstance(obj, kind):
        out.append(obj)
    for i in range(obj.get_child_count()):
        visible(obj.get_child(i), out, kind)
    return out


def rect(obj):
    a = lv.area()
    obj.get_coords(a)
    a = a._pointer[0]
    return a.x1, a.y1, a.x2, a.y2


def labels():
    out = []
    for root in (app.scr, lv.layer_top()):
        if root is None:
            continue
        for label in visible(root, []):
            value = label.get_text()
            if value.strip():
                out.append((label, value))
    return out


def find(text, nth=0, exact=False):
    hits = [(l, v) for l, v in labels() if (v == text if exact else text in v)]
    if len(hits) <= nth:
        raise LookupError('no visible label %r (nth=%d); visible: %r' % (text, nth, [v for _, v in labels()]))
    return hits[nth][0]


def target(text, nth=0, exact=False):
    """Centre of the nearest clickable ancestor of the label (what a finger aiming at the word would hit)."""
    obj = label = find(text, nth, exact)
    while obj is not None:
        if obj.has_flag(lv.OBJ_FLAG.CLICKABLE) and obj.get_parent() is not None:
            x1, y1, x2, y2 = rect(obj)
            if x2 - x1 < 780 or y2 - y1 < 460:
                return (x1 + x2) // 2, (y1 + y2) // 2, True
        obj = obj.get_parent()
    x1, y1, x2, y2 = rect(label)
    return (x1 + x2) // 2, (y1 + y2) // 2, False


def tap(x, y, settle=.9, down=.1):
    touch.update(x=int(x), y=int(y), down=True)
    pump(down)
    touch['down'] = False
    pump(settle)
    say('    tap (%d, %d)' % (x, y))


def tap_text(text, nth=0, exact=False, settle=.9):
    x, y, clickable = target(text, nth, exact)
    say('    aim at %r -> (%d, %d)%s' % (text, x, y, '' if clickable else '  [NOT CLICKABLE: plain label]'))
    tap(x, y, settle)


def hold(x, y, secs, settle=.9):
    touch.update(x=int(x), y=int(y), down=True)
    pump(secs)
    touch['down'] = False
    pump(settle)
    say('    hold (%d, %d) for %.2fs' % (x, y, secs))


def hold_text(text, secs, nth=0, settle=.9):
    x, y, _ = target(text, nth)
    say('    aim at %r' % text)
    hold(x, y, secs, settle)


def press_text(text, secs, nth=0):
    """Finger down and still held (to photograph a hold in progress)."""
    x, y, _ = target(text, nth)
    touch.update(x=x, y=y, down=True)
    pump(secs)


def release(settle=.9):
    touch['down'] = False
    pump(settle)


def drag(x0, y0, x1, y1, secs, keep=False, settle=.3):
    """Finger down at (x0, y0), slide to (x1, y1) over secs; keep=True leaves the finger down."""
    steps = max(2, int(secs / .03))
    touch.update(x=int(x0), y=int(y0), down=True)
    pump(.05)
    for i in range(1, steps + 1):
        touch.update(x=int(x0 + (x1 - x0) * i / steps), y=int(y0 + (y1 - y0) * i / steps))
        pump(secs / steps)
    say('    drag (%d, %d) -> (%d, %d) in %.1fs%s' % (x0, y0, x1, y1, secs, ' [finger still down]' if keep else ''))
    if not keep:
        touch['down'] = False
        pump(settle)


def wait(sec):
    pump(sec)


def shot(note):
    step[0] += 1
    pump(0.06)
    C.lv_refr_now(ffi.NULL)
    name = 'step-%02d' % (journeys.BASE[JOURNEY] + step[0])
    Image.frombuffer('RGB', (800, 480), bytes(ffi.buffer(FB)), 'raw', 'BGRX', 0, 1).save(OUT / (name + '.png'))
    say('\n== %s  %s' % (name, note))
    say('    view=%s overlay=%s' % (app.view, bool(app.overlay)))
    for line in printer.take_posts():
        say('    PRINTER GOT: ' + line)
    for line in actions:
        say('    ' + line)
    actions.clear()
    rows = sorted(((rect(l)[1], rect(l)[0], v) for l, v in labels()))
    for y, x, v in rows:
        say('      [%3d,%3d] %s' % (x, y, v.replace('\n', ' / ')))
    return name


api = SimpleNamespace(printer=printer, app=app, tap=tap, tap_text=tap_text, hold=hold, hold_text=hold_text,
                      press_text=press_text, release=release, drag=drag, wait=wait, shot=shot, say=say, labels=labels, find=find,
                      target=target, NET=NET, M=M, lv=lv, moon=moon)

def ux2_probe(s):
    import json
    import statistics
    from unittest.mock import patch

    strict = os.environ['UX2_EXPECT'] == 'after'
    p, a = s.printer, s.app
    p.set(mmu=dict(gate=0, filament='Loaded', gate_color=['e53935', '0b0b0b', '5479e6', '']))
    s.wait(1.8)
    hero = a.active_home_hero()
    assert hero is not None and hero.ok
    if strict:
        assert hero.color == 0xe53935 and hero.variant == bool(a.moon.light)
    s.shot('Ready within boot grace, red loaded, lamp on')
    s.tap_text('Light on', exact=True)
    s.shot('Lamp off within boot grace')
    if strict:
        assert not p.light and not hero.variant
    s.wait(10)
    s.drag(285, 240, 156, 240, .42)
    s.drag(285, 240, 156, 240, .42)
    s.shot('Hero turned away before print')
    journeys.printing(p, gate=0)
    s.wait(1.4)
    s.tap_text('Menu')
    s.wait(.6)
    assert a.printmode.lean
    hero = a.active_home_hero()
    assert hero is not None
    if strict:
        assert hero.frame == 0 and hero.timer is None
        assert s.find('Printing 38%', exact=True)
    s.shot('The print starts with the model facing front')
    reads = []

    def read(frame, light, bank):
        start = time.thread_time_ns()
        original(frame, light, bank)
        reads.append((frame, light, (time.thread_time_ns() - start) / 1e6))

    original = hero._read_base
    with patch.object(hero, '_read_base', side_effect=read):
        s.wait(1.1)
        assert len(reads) == 0
        p.set(mmu=dict(gate=2))
        s.wait(1.15)
        if strict:
            assert hero.color == 0x5479e6 and len(reads) == 1
        s.shot('Blue active slot during a LEAN print')
        p.set(mmu=dict(gate=1))
        s.wait(1.15)
        if strict:
            assert hero.color == 0x0b0b0b and len(reads) == 2
        s.shot('Nearly black filament with a light rim during the print')
        s.tap_text('Light off', exact=True)
        s.wait(.6)
        if strict:
            assert p.light and hero.variant and len(reads) == 3
        s.shot('Lamp on during the LEAN print')
        p.set(mmu=dict(filament='Unloaded'))
        s.wait(1.15)
        if strict:
            assert hero.color is None and len(reads) == 4
        s.shot('Unloaded during the print, with a bare tube')
        s.wait(1.1)
        if strict:
            assert len(reads) == 4 and hero.timer is None and hero.frame == 0
    print('LEAN base redraws after four independent input changes:', reads, flush=True)

    if strict:
        results = {}
        for color, name in ((0xe53935, 'bright'), (0x0b0b0b, 'dark-rim'), (None, 'unloaded')):
            updates, draws = [], []
            for _ in range(60):
                hero.update(0x5479e6, False, front=True)
                C.lv_refr_now(ffi.NULL)
                begin = time.thread_time_ns()
                assert hero.update(color, False, front=True)
                updates.append((time.thread_time_ns() - begin) / 1e6)
                C.lv_refr_now(ffi.NULL)
                draws.append((time.thread_time_ns() - begin) / 1e6)
            def describe(samples):
                return dict(median_ms=statistics.median(samples), p95_ms=sorted(samples)[56])
            results[name] = dict(update=describe(updates), update_and_draw=describe(draws))
        print('TINT_CPU ' + json.dumps(results), flush=True)
        frame, bank = hero.frame, hero.bank
        with patch.object(hero, '_read_base', wraps=original) as redraw:
            for pct in range(25, 75):
                hero.set_display_status(('printing', pct, pct, None))
            assert not redraw.called and (hero.frame, hero.bank) == (frame, bank)
        print('PASS: 50 progress-face paints without a base-frame read', flush=True)
        assert not hero.update(None, False, front=True)
        print('PASS: unchanged LEAN state produced no repaint', flush=True)

    def home_with_mode(state):
        with patch.object(a, 'desired_view', return_value=s.M.BROWSE_VIEWS['home']):
            p.set(**state)
            s.wait(1.2)
            assert a.view == s.M.BROWSE_VIEWS['home']
            return a.active_home_hero().display_status

    assert home_with_mode(dict(print_stats={'state': 'error'}, webhooks={'state': 'ready'}))[0] == 'error'
    s.shot('Error status with Home held open by host fixture')

journeys.BASE['ux2'] = 400
journeys.ux2 = ux2_probe
try:
    getattr(journeys, JOURNEY)(api)
finally:
    import re
    text = open(str(WORK / ('app-%s.log' % JOURNEY)), errors='replace').read()
    say('\napp log: %d Traceback, %d ERROR, %d WARNING' % (text.count('Traceback'), len(re.findall(' ERROR ', text)),
                                                         len(re.findall(' WARNING ', text))))
    LOG.close()
os._exit(0)
