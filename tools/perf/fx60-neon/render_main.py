"""Kobra S1 screen app (v2) - Python + LVGL 9 via Rinkhals' binding.

Implements the round-7 design (mockups/ui-v7.html) on top of Rinkhals' Moonraker, which drives the
stock firmware. Layout is absolute for the fixed 800x480 panel. All I/O lives in moon.py threads;
this file only builds screens and reacts to state.
"""
import logging
import logging.handlers
import os
import re
import sys
import time
import traceback

sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lvgl as lv  # noqa: E402
from fx_event_loop import InputEvents  # noqa: E402
from moon import Moon, parse_hex  # noqa: E402

time.tzset()   # TZ comes from kobra-ui.sh
logging.basicConfig(handlers=[logging.handlers.RotatingFileHandler('/tmp/kobra-ui.log', maxBytes=256 * 1024,
                                                                    backupCount=1)],
                    level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s', force=True)
log = logging.getLogger('ui')

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP_ONCE = os.path.join(HERE, '.skip-once')
ICONS = '/useremain/rinkhals/.current/opt/rinkhals/ui/assets/MaterialIcons-Regular.ttf'
DEBUG = os.environ.get('KOBRA_DEBUG')
DEMO = os.environ.get('KOBRA_DEMO')  # "printing" | "paused" to preview a state without printing

W, H = 800, 480
PRESSED = 0x0020
CIRCLE = 0x7FFF
BG, S, S2, S3 = 0x000000, 0x1c1f24, 0x2b2f36, 0x353a42
TX, TX2, TX3 = 0xffffff, 0xb9bec6, 0x8a9099
PRI, OK, BAD, WARN, DIM, SILVER = 0xf2f3f5, 0x4fd88a, 0xff4d64, 0xffc35a, 0x0e1013, 0xc9ced6
RAIL_W = 104
DIM_AFTER, DIM_LEVEL = int(os.environ.get('KOBRA_DIM_AFTER', '180')), 70
ACTIVE = ('printing', 'paused')

HOME_STATUS = {'paused': ('Paused', WARN), 'complete': ('Finished', OK),
               'cancelled': ('Stopped', TX2), 'error': ('Error', BAD)}
VIEWS = {name: (name, name) for name in ('offline', 'print', 'done', 'error')}
BROWSE_VIEWS = {name: ('browse', name) for name in ('home', 'files', 'start', 'filament', 'controls', 'settings')}
BROWSE_TABS = tuple(BROWSE_VIEWS[name] for name in ('home', 'filament', 'files', 'controls', 'settings'))
PENDING_LABELS = {'pause': 'Pausing…', 'resume': 'Resuming…', 'cancel': 'Stopping…'}
EMPTY = {}  # read-only fallback for missing status objects

IC = dict(menu=0xe5d2, sun=0xe518, pause=0xe034, play=0xe037, stop=0xe047, tune=0xe429, home=0xe88a,
          spool=0xe019, folder=0xe2c7, settings=0xe8b8, wifi=0xe63e, check=0xe5ca, back=0xe5cb,
          again=0xe042, power=0xe8ac, restart=0xe5d5, fwd=0xe5cc, info=0xe88e, delete=0xe872,
          load=0xe2c4, unload=0xe2c6, heat=0xe80e, move=0xe89f, sort=0xe164, close=0xe5cd, warn=0xe002,
          down=0xe5cf, swap=0xe8d5)

# ---------------------------------------------------------------- fonts
_fonts = {}
WEIGHTS = {'m': 'Medium', 's': 'SemiBold', 'b': 'Bold', 'x': 'ExtraBold'}
CJK = '/ac_lib/lib/qt/fonts/NotoSansHans-Medium.otf'


def font(size, w='m'):
    k = (size, w)
    if k not in _fonts:
        path = ICONS if w == 'i' else CJK if w == 'cjk' else os.path.join(HERE, 'fonts', 'Inter-%s.ttf' % WEIGHTS[w])
        _fonts[k] = lv.tiny_ttf_create_file(path, size)
    return _fonts[k]


# ---------------------------------------------------------------- small helpers
def num(x, d=0.0):
    try:
        v = float(x)
        return v if v == v else d
    except Exception:
        return d


def rgb(h):
    return (h >> 16) & 255, (h >> 8) & 255, h & 255


def mix(a, b, t):
    ra, ga, ba = rgb(a)
    rb, gb, bb = rgb(b)
    return (int(ra + (rb - ra) * t) << 16) | (int(ga + (gb - ga) * t) << 8) | int(ba + (bb - ba) * t)


def hsl(h):
    r, g, b = [c / 255 for c in rgb(h)]
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    d = mx - mn
    if d == 0:
        return 0, 0, l
    s = d / (1 - abs(2 * l - 1))
    if mx == r:
        hh = ((g - b) / d) % 6
    elif mx == g:
        hh = (b - r) / d + 2
    else:
        hh = (r - g) / d + 4
    return (hh * 60) % 360, s, l


def accent(c):
    """Filament color as accent, clamped away from red/green/near-black/near-white."""
    if c is None:
        return SILVER
    h, s, l = hsl(c)
    if l < .3 or l > .85 or s < .25 or h <= 15 or h >= 335 or 90 <= h <= 160:
        return SILVER
    return mix(c, 0xffffff, .18)


def ring_of(c):
    return 0x9aa0a8 if hsl(c)[2] < .3 else c


def color_name(c):
    if c is None:
        return ''
    h, s, l = hsl(c)
    if l > .9:
        return 'White'
    if l < .12:
        return 'Black'
    if s < .15:
        return 'Silver' if l > .7 else 'Grey' if l > .3 else 'Charcoal'
    if (h < 40 or h >= 335) and l < .37:
        return 'Brown' if 15 <= h < 40 else 'Maroon'
    for lim, name in ((12, 'Red'), (40, 'Orange'), (68, 'Yellow'), (160, 'Green'), (195, 'Teal'),
                      (255, 'Blue'), (290, 'Purple'), (335, 'Pink'), (361, 'Red')):
        if h < lim:
            return name
    return 'Red'


def color_dist(a, b):
    if a is None or b is None:
        return 0
    return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b)))


def mat_key(m):
    return (m or '').upper().replace('+', '').strip()


def mat_ok(want, have):
    w, h = mat_key(want), mat_key(have)
    return not w or w == '?' or w == h or w.startswith(h) or h.startswith(w)


def clock(t=None):
    lt = time.localtime(t or time.time())
    return '%d:%02d %s' % (lt.tm_hour % 12 or 12, lt.tm_min, 'AM' if lt.tm_hour < 12 else 'PM')


def dur(sec):
    sec = max(0, int(num(sec)))
    h, m = sec // 3600, (sec % 3600) // 60
    return '%dh %02dm' % (h, m) if h else '%dm' % max(m, 0 if sec < 60 else 1)


_TAIL = re.compile(r'(_plate\(\d+\))?(_[A-Za-z][A-Za-z0-9+\-]*)?_\d+(\.\d+)?(mm)?_(\d+d)?(\d+h)?(\d+m)?(\d+s)?$')


def short_name(path):
    """'1201-1646-Base plinth (top face down)_plate(01)_PLA_0.2_1h5m23s.gcode.3mf' -> 'Base plinth (top face down)'."""
    path = path or ''
    if '.3mf_temp/' in path:   # the firmware prints 'X.gcode.3mf_temp/plate_1.gcode' from 'X.gcode.3mf'
        path = path.split('.3mf_temp/')[0] + '.3mf'
    n = os.path.basename(path)
    for suf in ('.gcode.3mf', '.gcode', '.acm', '.3mf'):
        if n.lower().endswith(suf):
            n = n[:-len(suf)]
            break
    n = re.sub(r'^\d{4}-\d{4}-', '', n)
    n2 = _TAIL.sub('', n)
    n = n2 if n2.strip() else n
    return n.replace('_', ' ').strip() or os.path.basename(path or '')


def file_material(path, m):
    if m and m.get('tools'):
        return '+'.join(dict.fromkeys(t['type'] for t in m['tools'] if t['type'])) or ''
    mm = re.search(r'_(PLA|PETG|ABS|ASA|TPU|PA|PC)[^_]*_\d', os.path.basename(path or ''), re.I)
    return mm.group(1).upper() if mm else ''


# ---------------------------------------------------------------- widget primitives
GUARD = [lambda: False]   # App sets this: True while a touch must not press anything (screen waking)


def safe(fn):
    def w(*a, **k):
        try:
            return fn(*a, **k)
        except Exception:
            log.error(traceback.format_exc())
    return w


def widget_event(o, fn, code):
    # Rinkhals' generated binding defaults to a class-wide callback registry.
    # Limit these callbacks to the lifetime of their widget.
    if '_callbacks' not in vars(o):
        o._callbacks = {}
    o.add_event_cb(fn, code, None)


_retired_widgets = []


def release_widget_refs(_):
    # An event can replace the very widget that is dispatching it. Let LVGL
    # finish invoking the old cffi trampoline before releasing our last ref.
    _retired_widgets.clear()


def delete_widgets(obj, children_only=False):
    refs = getattr(lv, '_objects', None)
    if refs is None:
        obj.clean() if children_only else obj.delete()
        return
    deleted = []
    if children_only:
        for i in range(obj.get_child_count()):
            deleted.append(obj.get_child(i))
    else:
        deleted.append(obj)
    for child in deleted:
        for i in range(child.get_child_count()):
            deleted.append(child.get_child(i))
    if not deleted:
        return
    obj.clean() if children_only else obj.delete()
    for child in deleted:
        refs.pop(child._pointer, None)
    if not _retired_widgets:
        lv.async_call(release_widget_refs, None)
    _retired_widgets.extend(deleted)


def set_fill(o, color, opacity=255):
    o._base_fill = (color, opacity)
    o.set_style_bg_color(lv.color_hex(color), 0)
    o.set_style_bg_opa(opacity, 0)


def box(p, x, y, w, h, bg=None, r=0, border=None, bw=0, opa=255, outline=None):
    o = lv.obj(p)
    o.remove_style_all()
    o.set_pos(int(x), int(y))
    o.set_size(int(w), int(h))
    if bg is not None:
        set_fill(o, bg, opa)
    if r:
        o.set_style_radius(r, 0)
    if border is not None:
        o.set_style_border_color(lv.color_hex(border), 0)
        o.set_style_border_width(bw, 0)
        o.set_style_border_opa(255, 0)
    if outline is not None:   # selection ring drawn outside the box: doesn't shift the content
        o.set_style_outline_color(lv.color_hex(outline), 0)
        o.set_style_outline_width(3, 0)
        o.set_style_outline_opa(255, 0)
        o.set_style_outline_pad(0, 0)
    o.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    # plain boxes must not eat touches: only tap()/hold() make something pressable, so a press
    # anywhere on a button (its icon, its text column) reaches the button itself
    o.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    return o


def text(p, s, x, y, size=18, w='m', color=TX, width=None, align=None, ls=None, lines=1):
    l = lv.label(p)
    s = str(s)
    l.set_text(s)
    if w != 'i' and any(ord(ch) > 0x2E7F for ch in s):
        w = 'cjk'   # Inter has no CJK; Anycubic's Noto Sans CJK covers Latin too
    l.set_style_text_font(font(size, w), 0)
    l.set_style_text_color(lv.color_hex(color), 0)
    if ls is not None:
        l.set_style_text_letter_space(ls, 0)
    if width:
        l.set_width(int(width))
        l.set_height(int(size * 1.3 * lines))
        l.set_long_mode(lv.LABEL_LONG_MODE.DOTS)   # DOTS needs a fixed height; wraps up to `lines`
        if align == 'right':
            l.set_style_text_align(lv.TEXT_ALIGN.RIGHT, 0)
        elif align == 'center':
            l.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
    l.set_pos(int(x), int(y))
    return l


def icon(p, code, x, y, size=26, color=TX):
    return text(p, chr(code), x, y, size, 'i', color)


def tap(o, cb, pressed=None, ext=0):
    o.add_flag(lv.OBJ_FLAG.CLICKABLE)
    if ext:
        o.set_ext_click_area(ext)
    if pressed is not None:
        o.set_style_bg_color(lv.color_hex(pressed), PRESSED)
    run = safe(cb)
    widget_event(o, lambda e: None if GUARD[0]() else run(), lv.EVENT_CODE.CLICKED)
    return o


def hold(o, cb, w, h, secs=1.0, color=BAD):
    """Press-and-hold: a fill sweeps across while held; sliding off or lifting early cancels."""
    o.add_flag(lv.OBJ_FLAG.CLICKABLE)
    o.remove_flag(lv.OBJ_FLAG.PRESS_LOCK)       # sliding off sends PRESS_LOST -> cancel
    o.set_style_clip_corner(True, 0)
    fill = lv.obj(o)
    fill.remove_style_all()
    fill.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT)
    fill.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    fill.set_pos(0, 0)
    fill.set_size(0, int(h))
    fill.set_style_bg_color(lv.color_hex(color), 0)
    fill.set_style_bg_opa(80, 0)
    started = 0.0
    run = safe(cb)

    def stop():
        timer.pause()

    def step(_):
        try:
            el = time.monotonic() - started
            fill.set_width(int(w * min(1.0, el / secs)))
            if el >= secs:
                stop()
                fill.set_width(0)
                if not GUARD[0]():
                    run()
        except Exception:
            stop()
            log.error(traceback.format_exc())

    def down(e):
        nonlocal started
        if GUARD[0]():
            return
        started = time.monotonic()
        timer.reset()
        timer.resume()

    def up(e):
        stop()
        try:
            fill.set_width(0)
        except Exception:
            pass
    # Keep the trampoline with this widget. The generated binding otherwise keeps
    # timer callbacks forever in its module-level registry.
    step_cb = lv.ffi.callback('void (*)(lv_timer_t *)', step)
    o.hold_step = step_cb
    timer = lv.timer_create(step_cb, 30, None)
    if timer is None:
        raise RuntimeError('could not allocate hold timer')
    timer.pause()
    widget_event(o, down, lv.EVENT_CODE.PRESSED)
    widget_event(o, up, lv.EVENT_CODE.RELEASED)
    widget_event(o, up, lv.EVENT_CODE.PRESS_LOST)
    widget_event(o, lambda e: timer.delete(), lv.EVENT_CODE.DELETE)
    return o


def button(p, x, y, w, h, label, kind='n', ic=None, sub=None, cb=None, on_hold=None, size=20):
    bg = {'n': S, 'pri': PRI, 'dim': DIM, 'dng': S, 'tr': None, 's2': S2}[kind]
    fg = {'n': TX, 'pri': 0x000000, 'dim': 0x6b717a, 'dng': BAD, 'tr': TX2, 's2': TX}[kind]
    # disabled = darker than a live button, with a hairline so it still reads as a (sleeping) button
    o = box(p, x, y, w, h, bg=bg, r=16, border=0x23262c if kind == 'dim' else None, bw=2 if kind == 'dim' else 0)
    o.set_flex_flow(lv.FLEX_FLOW.ROW)
    o.set_flex_align(lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)
    o.set_style_pad_column(10, 0)
    o.set_style_pad_hor(10, 0)
    if ic is not None:
        if isinstance(ic, int):
            l = lv.label(o)
            l.set_text(chr(ic))
            l.set_style_text_font(font(28, 'i'), 0)
            l.set_style_text_color(lv.color_hex(fg), 0)
        else:
            holder = box(o, 0, 0, 30, 30)
            ic(holder, 0, 0)
    col = box(o, 0, 0, 10, 10)
    col.set_size(lv.SIZE_CONTENT, lv.SIZE_CONTENT)
    col.set_flex_flow(lv.FLEX_FLOW.COLUMN)
    col.set_style_pad_row(2, 0)
    if label:
        t = lv.label(col)
        t.set_text(label)
        t.set_style_text_font(font(size, 's'), 0)
        t.set_style_text_color(lv.color_hex(fg), 0)
    if sub:
        t2 = o.subtitle = lv.label(col)
        t2.set_text(sub)
        t2.set_style_text_font(font(18, 'm'), 0)
        t2.set_style_text_color(lv.color_hex(0x4a4f57 if kind == 'pri' else 0x5c626b if kind == 'dim' else TX2), 0)
    if kind == 'dim':
        return o
    if DEBUG and (cb or on_hold):
        def _dbg(e, label=label):
            c = e.get_code()
            if c in (1, 3, 8, 10, 11):
                log.info('dbg btn %r code=%s', label, c)
        widget_event(o, _dbg, lv.EVENT_CODE.ALL)
    if cb:
        tap(o, cb, mix(bg if bg is not None else 0, 0xffffff, .12) if kind != 'pri' else 0xc8cbd0)
    if on_hold:
        hold(o, on_hold, w, h, color=BAD if kind == 'dng' else PRI)
    return o


def spool(p, x, y, s, c, empty=False):
    if empty or c is None:
        o = box(p, x, y, s, s, r=CIRCLE, border=0x5c626b, bw=3)
        t = text(o, '+', 0, 0, max(18, s // 2), 'm', 0x5c626b)
        t.center()
        return o
    bw = max(4, s // 10)
    o = box(p, x, y, s, s, bg=c, r=CIRCLE, border=ring_of(c), bw=bw)
    inner = box(o, 0, 0, s - 2 * bw - 4, s - 2 * bw - 4, r=CIRCLE, border=0x000000, bw=2)
    inner.center()
    hub = box(o, 0, 0, max(6, int(s * .26)), max(6, int(s * .26)), bg=0x000000, r=CIRCLE)
    hub.center()
    return o


def pill(p, x, y, w, label, ic=None, cb=None, on=False, ic_color=None):
    o = box(p, x, y, w, 48, bg=S, r=14)
    cx = 12
    ref = None
    if ic:
        ref = icon(o, ic, cx, 10, 26, ic_color if ic_color is not None else (0xffd66b if on else TX))
        cx += 34
    text(o, label, cx, 13, 18, 's')
    if cb:
        tap(o, cb, S2, ext=8)   # 48 px visual, 64 px touch target
    return o, ref


def bar(p, x, y, w, h, color):
    track = box(p, x, y, w, h, bg=0x15171b, r=h // 2)
    fill = box(track, 0, 0, h, h, bg=color, r=h // 2)
    marker = box(p, x, y - 6, 4, h + 12, bg=0xffffff, r=2)
    return fill, marker


def thumb_box(p, x, y, w, h, m, small=False, bg=0x121418):
    """Thumbnail scaled to fit (never cropped). m = normalized metadata (or None while loading)."""
    o = box(p, x, y, w, h, bg=bg, r=14)
    o.set_style_clip_corner(True, 0)
    draw_thumbnail(o, w, h, m, small)
    return o


def draw_thumbnail(o, w, h, m, small):
    m = m or {}
    k = 'thumb_small' if small and m.get('thumb_small') else 'thumb'
    src = m.get(k)
    if src and os.path.exists(src):
        tw, th = m.get(k + '_w') or w, m.get(k + '_h') or h
        sc = min(w / tw, h / th, 2.0)
        im = lv.image(o)
        im.set_src(src)
        if abs(sc - 1) > .02:
            im.set_scale(int(256 * sc))
        im.center()
    else:
        ic = icon(o, IC['folder'] if m else IC['spool'], 0, 0, min(48, h // 2), 0x3a3f47)
        ic.center()


# ---------------------------------------------------------------- retained screens
class Region:
    """A small, transparent holder for widgets whose structure depends on printer data."""

    def __init__(self, parent, x, y, w, h, **style):
        self.obj = box(parent, x, y, w, h, **style)
        self.key = object()

    def update(self, key, draw, *args):
        if key == self.key:
            return False
        delete_widgets(self.obj, children_only=True)
        draw(self.obj, *args)
        self.key = key
        return True


class View:
    def __init__(self, key):
        self.key = key
        self.root = lv.obj(None)
        self.root.remove_style_all()
        self.root.set_style_bg_color(lv.color_hex(BG), 0)
        self.root.set_style_bg_opa(255, 0)
        self.root.set_style_text_color(lv.color_hex(TX), 0)
        self.root.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
        self.parts = []
        self.upd = []
        self.cache = {}
        self.last_parts = None
        self.label_log_at = {}


# ---------------------------------------------------------------- app
class App:
    def __init__(self):
        lv.init()
        self.disp = lv.linux_fbdev_create()
        lv.linux_fbdev_set_file(self.disp, '/dev/fb0')
        self.disp.set_rotation(lv.DISPLAY_ROTATION._180)
        self.touch = lv.evdev_create(lv.INDEV_TYPE.POINTER, '/dev/input/event0')
        self.touch.set_display(self.disp)
        lv.evdev_grab_device(self.touch)          # stock UI underneath never sees taps
        lv.evdev_set_calibration(self.touch, 0, 0, 800, 480)
        self.motion = None
        self.motion_pending = None
        self.motion_request = None
        effect = os.environ.get('KOBRA_FX60')
        if effect in ('slide', 'fade'):
            try:
                from fx60 import RailTransitions
                self.motion = RailTransitions(lv, self.disp, effect)
            except (ImportError, OSError, AttributeError, RuntimeError, ValueError):
                log.exception('FX60 unavailable')
        self.reset_touch_axes()
        self.input_events = InputEvents(lv, self.touch)
        self.backlight(255)                       # a crash while dimmed must not leave the screen dark
        self.last_touch = time.monotonic()
        self.finger = False
        self.dimmed = False
        self.swallow = False
        self.swallow_until = 0.0
        self.render_pending = False
        GUARD[0] = self.guard
        for code, fn in ((lv.EVENT_CODE.PRESSED, self._down), (lv.EVENT_CODE.RELEASED, self._up),
                         (lv.EVENT_CODE.PRESS_LOST, self._up)):
            try:
                widget_event(self.touch, lambda e, fn=fn: fn(), code)
            except Exception:
                log.warning('indev events unavailable')
        self.moon = Moon()
        self.tab = 'home'
        self.ctl_tab = 'heat'
        self.browse = False        # user left the print screen via Menu
        self.in_print = False
        self.print_seq = 0         # bumps each time a print starts (seen by us)
        self.done_seen = 0         # print_seq whose Done screen was dismissed
        self.err_seen = None       # print_seq whose print error was dismissed
        self.last_print = None     # {'file','result','duration','progress'}
        self.cur = {}              # live info about the running print
        self.sel_slot = 0
        self.start_file = None
        self.started_file = None   # what we last asked the printer to print
        self.files_page = 0
        self.sort = 'new'
        self.overrides = {}        # path -> {tool: gate} chosen on the Start screen
        self.dry_started = None    # (time, minutes) when this screen started the dryer
        self.overlay = None
        self.overlay_update = None
        self.startup_since = None
        self.attn = None
        self.targets = {}          # heater -> (target, monotonic) sent but not yet reported
        self.pending = None
        self.toast_obj = None
        self.toast_key = None
        self.toast_until = 0
        self.scr = None
        self.view = None
        self.screens = {}
        self.current = None
        self.prebuild_views = list(BROWSE_TABS)
        self.hidden_cursor = 0
        self.retry_at = 0.0
        self.failed_view = None
        self.view_failure_count = 0
        self._state = None
        self._gate_source = object()
        self._gate_inputs = None
        self._gates = []
        self._file_key = None
        self._file_source = None
        self._current_file = ''
        self._sorted_from = None
        self._sorted_files = []
        self.frame_pending = None
        self.fails = []
        self.k3_pid = None
        self.k3_scan = 0
        self.last_k3 = 0
        tick = safe(self.tick)
        lv.timer_create(lambda t: tick(), 400, None)
        tab = os.environ.get('KOBRA_TAB', 'home')   # dev: open a given tab
        if tab == 'start':
            for _ in range(40):
                if self.moon.files:
                    break
                time.sleep(.25)
            self.start_file = self.moon.files[int(os.environ.get('KOBRA_FILE', '0'))]['path'] if self.moon.files else None
        self.tab = tab
        self.render()

    @staticmethod
    def reset_touch_axes():
        """The kernel drops an ABS event whose value equals the last one reported, and LVGL's evdev
        reader starts from (0, 0). So the first touch after we start, if it lands on exactly the pixel
        of the last touch before, arrives with no coordinates and is read as a tap at (0, 0). Push an
        off-screen position (no press) so the next real touch always reports its X and Y."""
        import struct
        try:
            now = time.time()
            ev = lambda t, c, v: struct.pack('llHHi', int(now), int((now % 1) * 1e6), t, c, v)
            with open('/dev/input/event0', 'wb', buffering=0) as f:
                f.write(ev(3, 0x2f, 0) + ev(3, 0x35, -1) + ev(3, 0x36, -1) + ev(0, 0, 0))
        except Exception as e:
            log.warning('touch axis reset failed: %s', e)

    # ---------------------------------------------------------------- state helpers
    def st(self):
        if self._state is not None:
            return self._state
        if DEMO in ('printing', 'paused'):
            s = dict(self.moon.state)
            if not s.get('online'):
                return s
            fn = self.moon.files[0]['path'] if self.moon.files else 'demo.gcode'
            s.update({'print_stats': {'state': DEMO, 'filename': fn, 'print_duration': 2400, 'message': '',
                                      'info': {'current_layer': 48, 'total_layer': 119}},
                      'display_status': {'progress': .38}, 'virtual_sdcard': {'progress': .38}})
            m = dict(s.get('mmu') or {})
            m['gate'] = 1
            s['mmu'] = m
            return s
        return self.moon.state

    def pstate(self):
        return (self.st().get('print_stats') or EMPTY).get('state') or 'standby'

    def gates(self):
        m = self.st().get('mmu')
        if m is self._gate_source:
            return self._gates
        self._gate_source = m
        m = m or {}
        n = max(1, int(num(m.get('num_gates'), 4)) or 4)
        colors, materials, states = m.get('gate_color'), m.get('gate_material'), m.get('gate_status')
        inputs = (n, colors, materials, states)
        if self._gate_inputs != inputs:
            out = []
            for i in range(n):
                try:
                    c = parse_hex(colors[i])
                    out.append({'c': c if c is not None else 0x5c626b, 'mat': materials[i] or '?',
                                'ok': states[i] not in (0, None, -1)})
                except (TypeError, IndexError, KeyError):
                    out.append({'c': 0x5c626b, 'mat': '?', 'ok': False})
            self._gate_inputs, self._gates = inputs, out
        return self._gates

    def ttg(self):
        t = list((self.st().get('mmu') or {}).get('ttg_map') or [])
        return t if t else list(range(len(self.gates())))

    def active_gate(self):
        g = (self.st().get('mmu') or {}).get('gate', -1)
        return g if isinstance(g, int) and g >= 0 else None

    def dryer(self):
        u = ((self.st().get('mmu_machine') or {}).get('unit_0') or {})
        return {'on': (u.get('dryer_status') or 'stop') not in ('stop', ''), 'temp': num(u.get('dryer_temp')),
                'target': num(u.get('dryer_target_temp')), 'left': num(u.get('dryer_remaining'))}

    def homed(self):
        return (self.st().get('toolhead') or {}).get('homed_axes') or ''

    def heater(self, obj):
        h = self.st().get(obj) or {}
        t, tt = num(h.get('temperature')), num(h.get('target'))
        p = self.targets.get(obj)
        if p:
            if abs(p[0] - tt) < .5 or time.monotonic() - p[1] > 4:
                self.targets.pop(obj, None)
            else:
                tt = p[0]
        return t, tt

    def printing(self):
        return self.pstate() in ACTIVE

    # ---------------------------------------------------------------- touch / backlight
    def guard(self):
        # The touch that wakes a dim screen only wakes it - it must not press what's underneath.
        # (A full-screen shield object was tried first; hiding it mid-press broke later clicks.)
        return self.swallow or time.monotonic() < self.swallow_until

    def _down(self):
        if self.motion is not None:
            self.motion.request_finish()
        if self.dimmed:
            self.swallow = True
            self.wake()
        self.moon.set_touching(True)
        if DEBUG:
            try:
                log.info('dbg indev down dimmed=%s', self.dimmed)
                pt = lv.point()
                self.touch.get_point(pt)
                log.info('dbg point %d,%d', pt._pointer[0].x, pt._pointer[0].y)
            except Exception as e:
                log.info('dbg down %s', e)
        self.finger = True
        self.last_touch = time.monotonic()

    def _up(self):
        if self.swallow:
            self.swallow = False
            self.swallow_until = time.monotonic() + 0.4   # CLICKED may arrive just after RELEASED
        self.finger = False
        self.last_touch = time.monotonic()
        self.moon.set_touching(self.touch_pressed())
        if self.render_pending:
            lv.async_call(self.after_touch, None)

    def backlight(self, v):
        try:
            with open('/sys/class/backlight/backlight/brightness', 'w') as f:
                f.write(str(v))
        except Exception:
            pass

    def dim(self):
        self.backlight(DIM_LEVEL)
        self.dimmed = True

    def wake(self):
        if DEBUG:
            log.info('dbg wake')
        self.backlight(255)
        self.dimmed = False
        self.last_touch = time.monotonic()

    def after_touch(self, _):
        if self.render_pending and not self.touching(time.monotonic()):
            self.render()

    # ---------------------------------------------------------------- navigation
    def mode(self):
        st = self.st()
        if not st.get('online'):
            return 'offline'
        wh = st.get('webhooks') or {}
        if wh.get('state') == 'startup':
            if self.startup_since is None:
                self.startup_since = time.monotonic()
            return 'offline'
        self.startup_since = None
        if wh.get('state') not in (None, 'ready'):
            return 'error'
        ps = self.pstate()
        pst = st.get('print_stats') or {}
        if ps in ACTIVE:
            fn = self.cur_file()
            if not self.in_print or self.cur.get('file') != fn:   # a new print began (panel, slicer, anywhere)
                self.in_print = True
                self.print_seq += 1
                self.browse = False
                self.cur = {'file': fn}
            self.cur['progress'] = self.progress()
            self.cur['duration'] = num(pst.get('print_duration'))
            return 'browse' if self.browse else 'print'
        if self.in_print:   # the print just ended
            self.in_print = False
            res = ps if ps in ('complete', 'cancelled', 'error') else (
                'complete' if self.cur.get('progress', 0) >= .995 else 'cancelled')
            self.last_print = dict(self.cur, result=res, end=time.time())
        if ps == 'error' and self.err_seen != self.print_seq:
            return 'error'
        if self.last_print and self.last_print['result'] in ('complete', 'cancelled') and self.done_seen != self.print_seq:
            return 'done'
        return 'browse'

    def err_msg(self):
        st = self.st()
        wh = st.get('webhooks') or {}
        if wh.get('state') not in (None, 'ready'):
            return (wh.get('state_message') or 'The printer firmware stopped.').strip()
        return ((st.get('print_stats') or {}).get('message') or 'The print stopped with an error.').strip()

    def pending_kind(self):
        p = self.pending
        if not p:
            return None
        ps = self.pstate()
        k = p['kind']
        done = ((k == 'start' and ps in ACTIVE) or (k == 'pause' and ps == 'paused') or
                (k == 'resume' and ps == 'printing') or (k == 'cancel' and ps not in ACTIVE))
        n = self.moon.notice
        failed = n is not None and n[1] and n[2] >= p['t']
        late = time.monotonic() - p['t'] > (100 if k == 'start' else 40)
        if done or failed or late:
            self.pending = None
            if k == 'start':
                self.started_file = None
            if late and not done and not failed:
                self.moon.notice = ({'start': 'The printer didn\'t start the print. Nothing was changed.',
                                     'pause': 'The printer hasn\'t paused yet. Try Pause again.',
                                     'resume': 'The printer hasn\'t resumed yet. Try Resume again.',
                                     'cancel': 'The printer hasn\'t stopped yet. Hold Stop again.'}[k],
                                    True, time.monotonic())
            return None
        return k

    def act(self, kind, **kw):
        if DEBUG:
            log.info('dbg act %s', kind)
        if kind in PENDING_LABELS:
            state = self.pstate()
            if (state not in ACTIVE or self.pending_kind() == kind or
                    (kind == 'pause' and state != 'printing') or (kind == 'resume' and state != 'paused')):
                return
        self.pending = {'kind': kind, 't': time.monotonic()}
        self.moon.send(kind, **kw)
        self.render()

    def offline_long(self):
        now = time.monotonic()
        off, su = self.moon.offline_since, self.startup_since
        return (off is not None and now - off > 45) or (su is not None and now - su > 90)

    def signal_word(self):
        sig = self.moon.net.get('signal')
        return '' if sig is None else ('strong' if sig > -60 else 'ok' if sig > -72 else 'weak')

    def booting(self):
        st = self.st()
        wh = st.get('webhooks') or {}
        return wh.get('state') == 'startup' or (st.get('booting') and self.moon.offline_since is None)

    def go(self, tab=None):
        if tab:
            self.tab = tab
        self.render()

    def nav(self, k, *, rail=False):
        if self.motion is not None and self.motion.active:
            self.motion.request_finish()
            self.motion_pending = lambda: self.nav(k, rail=rail)
            return
        requested = BROWSE_VIEWS.get(k)
        if (rail and self.motion is not None and requested in BROWSE_TABS and self.view in BROWSE_TABS and
                requested != self.view and not self.dimmed and self.overlay is None and self.toast_obj is None and
                self.pstate() in ('standby', 'complete')):
            self.motion_request = (self.view, requested, time.monotonic_ns())
        self.tab = k
        if k == 'files':
            self.moon.refresh_files_on_open()
        self.render()

    def desired_view(self):
        mode = self.mode()
        if mode != 'browse':
            return VIEWS[mode]
        return BROWSE_VIEWS.get(self.tab) or ('browse', self.tab)  # includes the developer override

    def touch_pressed(self):
        return self.touch.get_state() == lv.INDEV_STATE.PRESSED.value

    def touching(self, now):
        # A missed RELEASED event must not freeze the UI indefinitely.
        # PRESS_LOST can happen on a slide while the finger is still down.
        return now - self.last_touch < 8 and (self.finger or self.touch_pressed())

    def render(self, view=None):
        """Show a view on explicit navigation or a printer mode transition."""
        if view is not None:   # tick already resolved the current state and pending action
            self.render_pending = False
            self.show_view(view)
            return
        if self.touching(time.monotonic()):
            # LVGL can dispatch CLICKED before its indev RELEASED callback.
            # Retry after the event dispatch instead of waiting on the UI tick.
            if not self.render_pending:
                self.render_pending = True
                lv.async_call(self.after_touch, None)
            return
        self.render_pending = False
        self._state = self.st()
        try:
            self.frame_pending = self.pending_kind()
            self.show_view(self.desired_view())
        finally:
            self._state = None

    def show_view(self, view):
        if self.motion is not None and self.motion.active:
            self.motion.request_finish()
            if self.motion_pending is None:
                self.motion_pending = lambda: self.render(view)
            return
        motion_request, self.motion_request = self.motion_request, None
        name = view[1]
        previous = self.current
        screen = self.screens.get(view)
        try:
            if screen is not previous:
                self.close_overlay()
            if screen is None:
                screen = View(view)
                self.use_view(screen)
                getattr(self, 'scr_' + name)()
                self.screens[view] = screen
            else:
                self.use_view(screen)
            changed = self.refresh_visible()
            self.refresh_labels()
            if screen is not previous:
                self.activate_view(screen)
            elif changed:
                self.scr.update_layout()
            self.view = view
            self.failed_view = None
            self.view_failure_count = 0
        except Exception:
            self.view_failed(view, screen, previous)
            return
        if previous is not None and previous is not screen and previous not in self.screens.values():
            delete_widgets(previous.root)
        if motion_request is not None and previous is not screen:
            old, expected, requested_ns = motion_request
            if view == expected:
                try:
                    self.motion.animate(screen.root, BROWSE_TABS.index(view) < BROWSE_TABS.index(old),
                                        old[1], view[1], requested_ns)
                except Exception:
                    log.exception('FX60 snapshot failed')
                    screen.root.invalidate()

    def activate_view(self, screen):
        # Finish layout before activation so the first touch has valid hit targets.
        screen.root.update_layout()
        lv.screen_load(screen.root)

    def use_view(self, screen):
        self.current = screen
        self.scr = screen.root
        self.upd = screen.upd
        self.cache = screen.cache

    def parts_changed(self, screen):
        # Most UI ticks fall between Moonraker polls. Skip structural checks
        # until a producer publishes new data. Explicit navigation always checks.
        moon = self.moon
        last = screen.last_parts
        return (last is None or last[0] is not self._state or last[1] != self.frame_pending or
                last[2] != moon.files_ver or last[3] != moon.meta_ver or last[4] is not moon.net or
                last[5] != moon.busy.get('filament') or last[6] != moon.busy.get('move') or
                last[7] != moon.busy.get('dryer'))

    def refresh_parts(self):
        moon = self.moon
        self.current.last_parts = (self._state, self.frame_pending, moon.files_ver, moon.meta_ver, moon.net,
                                   moon.busy.get('filament'), moon.busy.get('move'), moon.busy.get('dryer'))
        changed = False
        for update in self.current.parts:
            changed = update() or changed
        return changed

    def refresh_visible(self):
        changed = self.refresh_parts()
        if self.overlay_update is not None:
            changed = self.overlay_update() or changed
        return changed

    def refresh_hidden(self, now):
        previous = self.current
        key, screen = None, None
        if now - self.last_touch >= 2 and self.view != VIEWS['offline']:
            while self.prebuild_views:
                candidate = self.prebuild_views.pop(0)
                if candidate not in self.screens:
                    key = candidate
                    break
        if key is None:
            screens = tuple(self.screens.items())
            for offset in range(len(screens)):
                index = (self.hidden_cursor + offset) % len(screens)
                candidate, cached = screens[index]
                if cached is not previous and self.parts_changed(cached):
                    self.hidden_cursor = index + 1
                    key, screen = candidate, cached
                    break
        if key is None:
            return
        try:
            if screen is None:
                screen = View(key)
                self.use_view(screen)
                getattr(self, 'scr_' + key[1])()
            else:
                self.use_view(screen)
            self.refresh_parts()
            self.scr.update_layout()
            self.screens[key] = screen
        except Exception:
            log.exception('idle refresh %s failed', key[1])
            self.screens.pop(key, None)
            if screen is not None:
                delete_widgets(screen.root)
        finally:
            self.use_view(previous)

    def refresh_labels(self):
        for update in self.upd:
            try:
                update()
            except Exception:
                now = time.monotonic()
                logged = self.current.label_log_at
                if now >= logged.get(update, 0):
                    logged[update] = now + 30
                    log.exception('live label %s.%s failed', self.current.key[1], update.__qualname__)

    def view_failed(self, view, failed, previous):
        log.error('render %s failed:\n%s', view[1], traceback.format_exc())
        now = time.monotonic()
        self.fails = [t for t in self.fails if now - t < 60] + [now]
        if len(self.fails) > 20:
            log.error('screen keeps failing to draw; exiting so the supervisor restarts us')
            os._exit(1)
        if self.failed_view != view:
            self.failed_view, self.view_failure_count = view, 0
        self.view_failure_count += 1
        self.retry_at = now + 3 if self.view_failure_count < 3 else float('inf')
        self.close_overlay()
        self.screens.pop(view, None)
        if self.view == view and previous is not failed and previous not in self.screens.values():
            # Keep the existing fallback and its Restart button through retry failures.
            self.use_view(previous)
            if failed is not None:
                delete_widgets(failed.root)
            return
        self.use_view(View(view))
        self.scr_fallback(view[1])
        self.view = view
        self.scr.update_layout()
        lv.screen_load(self.scr)
        if failed is not None:
            delete_widgets(failed.root)
        if previous is not None and previous is not failed and previous not in self.screens.values():
            delete_widgets(previous.root)

    def scr_fallback(self, name):
        text(self.scr, 'This screen hit a problem', 40, 120, 34, 'x')
        text(self.scr, 'The printer is fine. The details are in /tmp/kobra-ui.log (%s).' % name, 40, 172, 18, 'm',
             TX2, width=720)
        button(self.scr, 40, 380, 340, 72, 'Home', 'pri', IC['home'],
               cb=lambda: (setattr(self, 'browse', True), setattr(self, 'tab', 'home'), self.render()))
        button(self.scr, 400, 380, 360, 72, 'Restart screen', 'n', IC['restart'], cb=lambda: os._exit(3))

    def tick(self):
        self._state = self.st()
        try:
            self.update_screen(time.monotonic())
        finally:
            self._state = None

    def update_screen(self, now):
        finger = self.touching(now)
        contact = finger or self.touch_pressed()
        self.moon.set_touching(contact)
        want = self.desired_view()
        pk = self.frame_pending = self.pending_kind()
        state = self.pstate()
        if self.attn is None or self.attn[0] != want[0] or self.attn[1] != state:
            if self.attn is not None and self.dimmed:
                self.wake()
            self.attn = want[0], state
        needs_view = want != self.view or (self.current is not self.screens.get(want) and now >= self.retry_at)
        switching = not finger and (needs_view or self.render_pending)
        if switching:
            self.render(want)
        elif want == self.view and self.current is self.screens.get(want):
            # The offline timeout can elapse without a new state snapshot.
            if not finger and (self.parts_changed(self.current) or want == VIEWS['offline']):
                try:
                    self.refresh_visible()
                except Exception:
                    self.view_failed(self.view, self.current, self.current)
            self.refresh_labels()
        if not finger:
            self.toast_tick(now, pk)
            if (not contact and not switching and pk is None and self.current is self.screens.get(want) and
                    (self.motion is None or not self.motion.active)):
                self.refresh_hidden(now)
        if now - self.last_k3 > 5:
            self.last_k3 = now
            self.keep_stock_paused()
        if not self.dimmed and not finger and now - self.last_touch > DIM_AFTER and want[0] in ('browse', 'print', 'done'):
            self.dim()

    # ---------------------------------------------------------------- toast (results of commands)
    def toast_tick(self, now, pk):
        """Command results. Info: a slim banner over the top bar's middle (title/temps/clock) for 6 s,
        so it never covers buttons. Error: a card that stays until tapped."""
        n = self.moon.notice
        source, stamp, msg, err = None, None, None, False
        if n is not None and (n[1] or now - n[2] < 6):
            source, stamp, msg, err = 'n', n[2], n[0], n[1]
        elif pk == 'start' and now - self.pending['t'] < 8:
            source, stamp = 'p', self.pending['t']
        if source is None:
            if self.toast_key is None:
                return
            key = None
        elif self.toast_key is not None and self.toast_key[0] == source and self.toast_key[1] == stamp:
            return
        else:
            key = source, stamp
        if source == 'p':
            msg = 'Starting %s. The printer checks the filament and heats up first.' % short_name(self.started_file or '')
        if key != self.toast_key:
            if self.toast_obj is not None:
                delete_widgets(self.toast_obj)
                self.toast_obj = None
            self.toast_key = key
            if msg and err:
                t = box(lv.layer_top(), 0, 0, W, H, bg=0x000000, opa=150)
                c = box(t, 120, 110, 560, 236, bg=0x2a1218, r=20, border=BAD, bw=2)
                icon(c, IC['warn'], 22, 22, 30, BAD)
                text(c, msg, 66, 22, 20, 'm', TX, width=470, lines=5)
                button(c, 22, 156, 512, 60, 'OK', 's2')
                tap(t, self.dismiss_toast)
                self.toast_obj = t
            elif msg:
                t = box(lv.layer_top(), 150, 4, 500, 56, bg=S3, r=14)
                icon(t, IC['info'], 12, 15, 24, TX2)
                l = text(t, msg, 46, 0, 18, 'm', TX, width=444)
                l.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
                l.set_height(lv.SIZE_CONTENT)
                l.align(lv.ALIGN.LEFT_MID, 46, 0)
                tap(t, self.dismiss_toast)
                self.toast_obj = t

    def dismiss_toast(self):
        if self.toast_obj is not None:
            self.toast_obj.add_flag(lv.OBJ_FLAG.HIDDEN)
        self.moon.notice = None

    # ---------------------------------------------------------------- Anycubic's UI stays paused
    def keep_stock_paused(self):
        pid = self.k3_pid
        if pid is None or not os.path.exists('/proc/%d' % pid):
            if time.monotonic() - self.k3_scan < 30 and pid is None:
                return
            self.k3_scan = time.monotonic()
            pid = None
            for p in os.listdir('/proc'):
                if p.isdigit():
                    try:
                        with open('/proc/%s/comm' % p) as f:
                            if f.read().strip() == 'K3SysUi':
                                pid = int(p)
                                break
                    except Exception:
                        pass
            self.k3_pid = pid
        if pid is None:
            return
        try:
            with open('/proc/%d/stat' % pid) as f:
                state = f.read().split(') ', 1)[1][0]
            if state != 'T':
                os.kill(pid, 19)   # SIGSTOP
                log.info('re-paused K3SysUi %d', pid)
                self.scr.invalidate()   # it may have drawn over us before the pause
        except Exception:
            pass

    def setx(self, key, label, value):
        """set_text only when changed (keeps redraws partial)."""
        if self.cache.get(key) != value:
            label.set_text(value)
            self.cache[key] = value

    def set_formatted(self, key, label, value, template):
        if self.cache.get(key) != value:
            label.set_text(template % value)
            self.cache[key] = value

    def meta(self, path):
        return self.moon.meta(path) if path else {}

    # ---------------------------------------------------------------- shared chrome
    def rail(self):
        r = box(self.scr, 0, 0, RAIL_W, H, bg=0x0a0b0d)
        name = self.current.key[1]
        items = [('home', IC['home'], 'Home'), ('filament', IC['spool'], 'Filament'), ('files', IC['folder'], 'Files'),
                 ('controls', IC['tune'], 'Controls')]
        for i, (k, ic, lab) in enumerate(items + [('settings', IC['settings'], 'Settings')]):
            y = 8 + i * 80 if k != 'settings' else H - 8 - 76
            on = name == k or (k == 'files' and name == 'start')
            it = box(r, 6, y, 92, 76, bg=S if on else None, r=16)
            c = TX if on else TX3
            icon(it, ic, 30, 8, 32, c)
            text(it, lab, 0, 44, 18, 's', c, width=92, align='center')
            tap(it, (lambda k=k: self.nav(k, rail=True)), S2)

    def topbar(self, x0, title=None, left=None, full=False):
        y = 6 if not full else 10
        cx = x0
        rx = W - 18 - 118
        if left:
            left(cx, y)
            cx += 140
        if title:
            text(self.scr, title, cx, y + 13, 22, 's', TX, width=max(60, (rx - 112 - 98 - 138) - cx - 12))
        light = bool(self.moon.light)
        _, sun = pill(self.scr, rx, y, 118, 'Light', IC['sun'], cb=self.toggle_light, on=light)
        self.cache['tb_l'] = light
        tl = text(self.scr, '', rx - 112, y + 13, 20, 'm', TX2, width=100, align='right')
        bl = text(self.scr, '', rx - 112 - 98, y + 13, 20, 's', TX, width=90, align='right')
        nl = text(self.scr, '', rx - 112 - 98 - 138, y + 13, 20, 's', TX, width=130, align='right')
        minute = None
        stale = None

        def u():
            nonlocal stale, minute
            st = self.st()
            t = time.time()
            current_minute, is_stale = int(t) // 60, bool(st.get('stale'))
            if stale != is_stale or (not is_stale and minute != current_minute):
                tl.set_text('reconnecting' if is_stale else clock(t))
                stale, minute = is_stale, current_minute
            self.set_formatted('tb_n', nl, round(num((st.get('extruder') or EMPTY).get('temperature'))), 'Nozzle %d°')
            self.set_formatted('tb_b', bl, round(num((st.get('heater_bed') or EMPTY).get('temperature'))), 'Bed %d°')
            on = bool(self.moon.light)
            if self.cache.get('tb_l') != on:
                self.cache['tb_l'] = on
                sun.set_style_text_color(lv.color_hex(0xffd66b if on else TX), 0)
        self.upd.append(u)

    def toggle_light(self):
        self.moon.send('light', on=not self.moon.light, what='Light')
        self.render()

    def strip(self, x, y, w):
        row = Region(self.scr, x - 3, y - 3, w + 6, 78)
        tiles = []

        def refresh():
            gs = self.gates()
            n = len(gs)
            sw = (w - 8 * (n - 1)) // n
            changed = False
            if n != len(tiles):
                delete_widgets(row.obj, children_only=True)
                tiles[:] = [Region(row.obj, i * (sw + 8), 0, sw + 6, 78) for i in range(n)]
                changed = True
            act, printing = self.active_gate(), self.printing()
            for i, g in enumerate(gs):
                on = act == i and g['ok']
                changed = tiles[i].update((g, on, on and printing), self.strip_tile, i, sw, g, on, printing) or changed
            return changed

        self.current.parts.append(refresh)

    def strip_tile(self, parent, i, sw, g, on, printing):
        o = box(parent, 3, 3, sw, 72, bg=S, r=16, outline=accent(g['c']) if on and printing else None)
        if g['ok']:
            spool(o, 12, 13, 46, g['c'])
            text(o, g['mat'], 68, 12, 20, 'b', width=sw - 74)
            sub = ('Feeding' if printing else 'In toolhead') if on else color_name(g['c'])
            text(o, sub, 68, 38, 18, 's' if on else 'm', accent(g['c']) if on else TX2, width=sw - 74)
        else:
            spool(o, 12, 13, 46, 0, empty=True)
            text(o, 'Empty', 68, 12, 20, 'b', TX3)
            text(o, 'slot %d' % (i + 1), 68, 38, 18, 'm', TX3)
        tap(o, (lambda i=i: (setattr(self, 'sel_slot', i), self.nav('filament'))), S2)

    # ---------------------------------------------------------------- filament planning
    def plan(self, path, m):
        """Which ACE slot feeds each tool the file uses. Rows: {'t','want','color','g','status'}
        status: ok | mismatch (slot loaded, other material) | empty (nothing usable loaded)."""
        gs = self.gates()
        ttg = self.ttg()
        over = self.overrides.get(path, {})
        rows, used = [], set()
        for tl in (m or {}).get('tools') or [{'t': 0, 'type': '', 'color': None}]:
            t, want = tl['t'], tl['type']
            if t in over and over[t] < len(gs) and gs[over[t]]['ok']:
                g = over[t]
            else:
                cur = ttg[t] if t < len(ttg) else t
                cands = [i for i, gg in enumerate(gs) if gg['ok'] and mat_ok(want, gg['mat'])]
                if cur in cands and cur not in used:
                    g = cur
                elif cands:
                    g = min(cands, key=lambda i: (i in used, color_dist(tl['color'], gs[i]['c'])))
                else:
                    g = None
            gate = gs[g] if g is not None and g < len(gs) else None
            status = 'ok' if gate and gate['ok'] and mat_ok(want, gate['mat']) else 'mismatch' if gate and gate['ok'] else 'empty'
            if status == 'ok' and any(r['g'] == g and color_dist(r['color'], tl['color']) > 3000 for r in rows):
                status = 'shared'   # two different colours would come out of one spool
            if g is not None:
                used.add(g)
            rows.append({'t': t, 'want': want, 'color': tl['color'], 'g': g, 'status': status})
        for r in rows:   # mark the first user of a shared slot too
            if r['status'] == 'ok' and any(o['status'] == 'shared' and o['g'] == r['g'] for o in rows):
                r['status'] = 'shared'
        return rows

    def plan_problem(self, rows):
        bad = [r for r in rows if r['status'] != 'ok']
        if not bad:
            return None
        r = next((x for x in bad if x['status'] == 'empty'), None) or next((x for x in bad if x['status'] == 'mismatch'), bad[0])
        if r['status'] == 'empty':
            return 'No %s loaded' % (r['want'] or 'filament')
        if r['status'] == 'shared':
            n = sum(1 for x in rows if x['g'] == r['g'])
            return '%d colours share slot %d' % (n, r['g'] + 1)
        return 'Slot %d isn\'t %s' % (r['g'] + 1, r['want'])

    # ---------------------------------------------------------------- screens: browse
    def scr_home(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, None)
        dot = box(self.scr, x0 + 2, 24, 12, 12, bg=OK, r=CIRCLE)
        label = text(self.scr, '', x0 + 22, 19, 22, 's', OK, width=150)
        lw = w - 206 - 14
        hero = Region(self.scr, x0, 64, lw, 316)
        rx = x0 + lw + 14
        cards = [Region(self.scr, rx, 64 + i * 126, 206, 118) for i in range(2)]
        button(self.scr, rx, 316, 206, 64, 'All files', 'n', IC['folder'], cb=lambda: self.nav('files'), size=18)
        self.strip(x0, 392, w)
        progress_label = None

        def draw_hero(parent, fn, m, printing, starting, history):
            nonlocal progress_label
            progress_label = None
            if not fn and not printing:
                text(parent, 'No print files yet', 0, 66, 26, 'b')
                text(parent, 'Send one from Anycubic Slicer Next or OrcaSlicer.', 0, 102, 18, 'm', TX2, width=lw)
                return
            hb = thumb_box(parent, 0, 0, lw, 178, m)
            tap(hb, self.back_to_print if printing else lambda: self.open_start(fn))
            text(parent, short_name(fn), 2, 186, 26, 'x', width=lw - 4)
            if printing:
                progress_label = text(parent, '', 2, 220, 20, 's', TX, width=lw)
                self.cache.pop('h_p', None)
                button(parent, 0, 244, lw, 72, 'Back to print', 'pri', IC['fwd'], cb=self.back_to_print)
            else:
                bits = ['starting' if starting else 'last print' if history else 'newest file']
                if m and m.get('time'):
                    bits.append(dur(m['time']))
                mat = file_material(fn, m)
                if mat:
                    bits.append(mat)
                text(parent, ' · '.join(bits), 2, 220, 18, 'm', TX2, width=lw)
                if starting:
                    button(parent, 0, 244, lw, 72, 'Starting…', 'dim')
                else:
                    button(parent, 0, 244, lw, 72, 'Print again' if history else 'Print', 'pri', IC['play'],
                           cb=lambda: self.open_start(fn))

        def refresh():
            ps = self.pstate()
            printing = ps in ACTIVE
            starting = self.frame_pending == 'start'
            self.home_status(dot, label, ps, starting)
            recent = self.moon.files[:3]
            hist = next((j for j in self.moon.history if j.get('exists', True)), None)
            last = hist['filename'] if hist else (recent[0]['path'] if recent else None)
            if starting and self.started_file:
                last = self.started_file
            fn = self.cur_file() if printing else last
            m = self.meta(fn) if fn else None
            changed = hero.update((fn, m, printing, starting, bool(hist)), draw_hero, fn, m, printing, starting, bool(hist))
            others = [f['path'] for f in recent if f['path'] != last][:2]
            for i, card in enumerate(cards):
                path = others[i] if i < len(others) else None
                m = self.meta(path) if path else None
                changed = card.update((path, m), self.home_file, path, m) or changed
            return changed

        def live():
            if progress_label is not None:
                self.setx('h_p', progress_label, '%d%% · %s left' % (self.progress() * 100, dur(self.time_left())))

        self.current.parts.append(refresh)
        self.upd.append(live)

    def home_status(self, dot, label, ps, starting):
        if starting:
            status = 'Starting…', TX
        elif ps == 'printing':
            status = 'Printing', accent(self._feed_color())
        else:
            status = HOME_STATUS.get(ps, ('Ready', OK))
        self.setx('home_status', label, status[0])
        if self.cache.get('home_status_color', OK) != status[1]:
            self.cache['home_status_color'] = status[1]
            dot.set_style_bg_color(lv.color_hex(status[1]), 0)
            label.set_style_text_color(lv.color_hex(status[1]), 0)

    def home_file(self, parent, path, m):
        if not path:
            return
        t = box(parent, 0, 0, 206, 118, bg=S, r=16)
        thumb_box(t, 6, 6, 194, 66, m, small=True, bg=S)
        text(t, short_name(path), 12, 74, 18, 's', width=184)
        text(t, ' · '.join(b for b in (dur(m['time']) if m and m.get('time') else '', file_material(path, m)) if b),
             12, 94, 18, 'm', TX2, width=184)
        tap(t, lambda: self.open_start(path), S2)

    def sorted_files(self):
        files = self.moon.files
        if self.sort == 'new':
            return files
        if self._sorted_from is not files:
            self._sorted_from = files
            self._sorted_files = sorted(files, key=lambda f: short_name(f['path']).lower())
        return self._sorted_files

    def scr_files(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, 'Files')
        count = text(self.scr, '', x0 + 2, 74, 18, 'm', TX2, width=90)
        sort = Region(self.scr, x0 + 88, 54, 166, 64)
        pager = Region(self.scr, x0 + w - 226, 56, 226, 60)
        empty = Region(self.scr, x0, 180, w, 64)
        tw, th = (w - 16) // 3, (H - 124 - 16 - 8) // 2
        grid = box(self.scr, x0, 124, w, 2 * th + 8)
        tiles = []
        for i in range(6):
            tile = box(grid, i % 3 * (tw + 8), i // 3 * (th + 8), tw, th, bg=S, r=16)
            tile.add_flag(lv.OBJ_FLAG.HIDDEN)
            tile.file_path = None
            thumbnail = Region(tile, 8, 8, tw - 16, th - 96, bg=0x15181c, r=14)
            thumbnail.obj.set_style_clip_corner(True, 0)
            name = text(tile, '', 12, th - 84, 18, 's', width=tw - 24, lines=2)
            footer = Region(tile, 12, th - 34, tw - 24, 30)
            tap(tile, lambda tile=tile: self.open_start(tile.file_path) if tile.file_path else None, S2)
            tiles.append((tile, thumbnail, name, footer))
        plans = [None] * len(tiles)
        problems = [None] * len(tiles)

        def change_sort():
            self.sort = 'name' if self.sort == 'new' else 'new'
            self.files_page = 0
            self.render()

        def draw_sort(parent):
            pill(parent, 8, 8, 150, 'Newest' if self.sort == 'new' else 'A to Z', IC['sort'], cb=change_sort)

        def draw_empty(parent, has_files):
            if not has_files:
                text(parent, 'No print files on the printer', 2, 0, 26, 'b')
                text(parent, 'Slice in Anycubic Slicer Next or OrcaSlicer and send it to the printer.', 2, 38, 18,
                     'm', TX2, width=w)

        def refresh():
            files = self.sorted_files()
            total = len(files)
            pages = max(1, (total + 5) // 6)
            page = self.files_page = max(0, min(self.files_page, pages - 1))
            self.setx('files_count', count, '%d file%s' % (total, '' if total == 1 else 's'))
            changed = sort.update(self.sort, draw_sort)
            changed = pager.update((page, pages), self.files_pager, page, pages) or changed
            changed = empty.update(bool(files), draw_empty, bool(files)) or changed
            gates = self.gates()
            mapping = (self.st().get('mmu') or {}).get('ttg_map')
            for i, (tile, thumbnail, name, footer) in enumerate(tiles):
                index = page * 6 + i
                path = files[index]['path'] if index < total else None
                if path != tile.file_path:
                    if not path:
                        tile.add_flag(lv.OBJ_FLAG.HIDDEN)
                    else:
                        if not tile.file_path:
                            tile.remove_flag(lv.OBJ_FLAG.HIDDEN)
                        title = short_name(path)
                        weight = 'cjk' if any(ord(ch) > 0x2E7F for ch in title) else 's'
                        font_key = 'file_font%d' % i
                        if self.cache.get(font_key, 's') != weight:
                            name.set_style_text_font(font(18, weight), 0)
                            self.cache[font_key] = weight
                        self.setx('file_name%d' % i, name, title)
                    tile.file_path = path
                    changed = True
                if not path:
                    continue
                m = self.meta(path)
                preview = m or EMPTY
                source_key = 'thumb_small' if preview.get('thumb_small') else 'thumb'
                thumb = (path, preview.get(source_key), preview.get(source_key + '_w'),
                         preview.get(source_key + '_h'), bool(preview))
                changed = thumbnail.update(thumb, draw_thumbnail, tw - 16, th - 96, m, True) or changed
                plan = (path, m, gates, mapping, self.overrides.get(path)) if m is not None else None
                if plan != plans[i]:
                    plans[i] = plan
                    problems[i] = self.plan_problem(self.plan(path, m)) if plan else None
                problem = problems[i]
                changed = footer.update((path, m, problem), self.file_tile_detail, tw - 24, path, m, problem) or changed
            return changed

        self.current.parts.append(refresh)

    def files_pager(self, parent, page, pages):
        if pages <= 1:
            return
        text(parent, '%d / %d' % (page + 1, pages), 0, 18, 18, 'm', TX2, width=80, align='right')
        for x, icon_name, offset in ((90, 'back', -1), (162, 'fwd', 1)):
            target = page + offset
            enabled = 0 <= target < pages
            button(parent, x, 0, 64, 60, '', 'n' if enabled else 'dim', IC[icon_name],
                   cb=lambda target=target: (setattr(self, 'files_page', target), self.render()))

    def file_tile_detail(self, parent, w, path, m, prob):
        cols = [tl['color'] for tl in (m or {}).get('tools', [])][:4]
        if prob:   # the problem gets the whole line
            text(parent, re.sub(r'^\d+ colours', 'Colours', prob), 0, 0, 18, 's', BAD, width=w)
        else:
            dots_w = len(cols) * 20 + (6 if cols else 0)
            for j, cc in enumerate(cols):
                box(parent, j * 20, 5, 14, 14, bg=cc if cc is not None else 0x777777, r=CIRCLE,
                    border=0x555a62, bw=1)
            if m is None:
                text(parent, '…', dots_w, 0, 18, 'm', TX3)
            else:
                mat = file_material(path, m) if len(cols) < 2 else ''
                bits = [b for b in (mat, dur(m['time']) if m.get('time') else '') if b]
                text(parent, ' · '.join(bits), dots_w, 0, 18, 'm', TX2, width=w - dots_w)

    def open_start(self, path):
        self.start_file = path
        self.tab = 'start'
        self.render()

    def scr_start(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, None, left=lambda x, y: pill(self.scr, x, y, 120, 'Files', IC['back'], cb=lambda: self.nav('files')))
        header = Region(self.scr, x0, 66, w, 116)
        missing = Region(self.scr, x0, 140, w, H - 140)
        cw = (w - 8) // 2
        tiles = [Region(self.scr, x0 + i % 2 * (cw + 8) - 3, 187 + i // 2 * 66, cw + 6, 64)
                 for i in range(4)]
        hint = Region(self.scr, x0, 190, w, 194)
        y, bw4 = H - 16 - 72, (w - 16) // 4
        actions = Region(self.scr, x0, y, 2 * (bw4 + 8), 72)
        submit = Region(self.scr, x0 + 2 * (bw4 + 8), y, w - 2 * (bw4 + 8), 72)
        previous_plan = None
        rows = []
        known_files = None
        known_path = None
        exists = False

        def draw_missing(parent, show):
            if show:
                text(parent, 'That file is gone', 0, 0, 26, 'b')
                button(parent, 0, H - 88 - 140, 260, 72, 'Back to files', 'n', IC['back'], cb=lambda: self.nav('files'))

        def draw_actions(parent, path):
            if path:
                button(parent, 0, 0, bw4, 72, 'Cancel', cb=lambda: self.nav('files'))
                button(parent, bw4 + 8, 0, bw4, 72, 'Delete', 'dng', IC['delete'], sub='Hold',
                       on_hold=lambda: self.delete_file(path), size=18)

        def refresh():
            nonlocal previous_plan, rows, known_files, known_path, exists
            path, files = self.start_file, self.moon.files
            if path != known_path or files is not known_files:
                exists = bool(path and any(f['path'] == path for f in files))
                known_path, known_files = path, files
            path = path if exists else None
            m = self.meta(path) if path else None
            gates = self.gates()
            mapping = (self.st().get('mmu') or {}).get('ttg_map')
            plan = (path, m, gates, mapping, self.overrides.get(path))
            if plan != previous_plan:
                rows = self.plan(path, m) if m is not None else []
                previous_plan = plan

            changed = missing.update(not exists, draw_missing, not exists)
            changed = header.update((path, m), self.start_header, w, path, m) or changed
            for i, tile in enumerate(tiles):
                row = rows[i] if i < len(rows) else None
                gate = gates[row['g']] if row and row['g'] is not None else None
                changed = tile.update((path, row, gate), self.start_slot_tile, cw, path, row, gate) or changed
            changed = hint.update((rows, gates), self.start_hint, w, rows, gates) or changed
            changed = actions.update(path, draw_actions, path) or changed
            busy = 'Printer busy' if self.printing() else 'Starting…' if self.frame_pending == 'start' else None
            changed = submit.update((path, rows, busy), self.start_submit, w - 2 * (bw4 + 8), path, rows, busy) or changed
            return changed

        self.current.parts.append(refresh)

    def start_header(self, parent, w, p, m):
        if not p:
            return
        thumb_box(parent, 0, 0, 230, 110, m)
        text(parent, short_name(p), 248, 4, 24, 'x', width=w - 250, lines=2)
        bits = []
        if m:
            if m.get('time'):
                bits.append(dur(m['time']))
            if m.get('weight'):
                bits.append('%d g' % round(num(m['weight'])))
            if m.get('layers'):
                bits.append('%d layers' % m['layers'])
            if m.get('swaps'):
                bits.append('%d swaps' % m['swaps'])
        if m is not None and m.get('failed'):
            text(parent, "Couldn't read this file's details. Check the slot below.", 248, 74, 18, 'm', WARN, width=w - 250)
        else:
            text(parent, ' · '.join(bits) if m is not None else 'Reading the file…', 248, 74, 18, 'm', TX2, width=w - 250)

    def start_slot_tile(self, parent, cw, path, row, gate):
        if row is None:
            return
        bad = row['status'] != 'ok'
        o = box(parent, 3, 3, cw, 58, bg=S, r=14, outline=BAD if bad else None)
        box(o, 14, 19, 20, 20, bg=row['color'] if row['color'] is not None else 0x777777, r=CIRCLE,
            border=0x555a62, bw=1)
        text(o, ('%s %s' % (color_name(row['color']), row['want'])).strip() or 'Any filament', 44, 17, 19, 's',
             width=cw - 44 - 166)
        spool(o, cw - 156, 13, 32, gate['c'] if gate else None, empty=not gate)
        text(o, ('Slot %d' % (row['g'] + 1)) if gate else 'Pick a slot', cw - 116, 8, 18, 's', BAD if bad else TX, width=86)
        text(o, ('shared' if row['status'] == 'shared' else gate['mat'] + ('  ✓' if not bad else '')) if gate else 'none loaded',
             cw - 116, 30, 18, 'm', BAD if bad else OK, width=86)
        icon(o, IC['down'], cw - 32, 16, 26, TX2)
        tap(o, lambda: self.pick_slot(path, row), S2)

    def start_hint(self, parent, w, rows, gates):
        if not rows:
            return
        prob = [r for r in rows if r['status'] != 'ok']
        yy = 134  # reserved space for up to four metadata-derived slot rows
        if prob:
            r = next((x for x in prob if x['status'] == 'empty'), None) or \
                next((x for x in prob if x['status'] == 'mismatch'), prob[0])
            if r['status'] == 'empty':
                why = 'No slot has %s loaded.' % (r['want'] or 'filament')
            elif r['status'] == 'shared':
                why = '%s. Those colours print from one spool.' % self.plan_problem(rows)
            else:
                why = 'Slot %d has %s; this file wants %s.' % (r['g'] + 1, gates[r['g']]['mat'], r['want'])
            text(parent, why, 2, yy, 18, 's', BAD, width=w)
            text(parent, 'Tap a row to pick another slot, or load a spool - this updates by itself.', 2, yy + 24, 18,
                 'm', TX2, width=w)
        else:
            text(parent, 'Tap a row to use a different slot.', 2, yy, 18, 'm', TX3, width=w)

    def start_submit(self, parent, w, path, rows, busy):
        if not path:
            return
        if not rows:
            button(parent, 0, 0, w, 72, 'Reading file…', 'dim')
        elif busy:
            button(parent, 0, 0, w, 72, busy, 'dim')
        elif any(r['status'] == 'empty' for r in rows):
            button(parent, 0, 0, w, 72, 'Load filament first', 'dim')
        elif any(r['status'] != 'ok' for r in rows):
            mism = any(r['status'] == 'mismatch' for r in rows)
            button(parent, 0, 0, w, 72, 'Start anyway', 'n', IC['play'],
                   sub='Hold · material differs' if mism else 'Hold · colours share a slot',
                   on_hold=lambda: self.start_print(path, rows))
        else:
            button(parent, 0, 0, w, 72, 'Start print', 'pri', IC['play'], cb=lambda: self.start_print(path, rows))

    def open_overlay(self):
        self.close_overlay()
        ov = self.overlay = box(self.scr, 0, 0, W, H, bg=0x000000, opa=210)

        def close():
            if self.overlay is ov:
                self.close_overlay()
        tap(ov, close)                # tap outside closes
        return ov, close

    def close_overlay(self):
        ov = self.overlay
        self.overlay = self.overlay_update = None
        if ov is not None:
            delete_widgets(ov)

    def pick_slot(self, path, row):
        tool = row['t']
        ov, close = self.open_overlay()
        pnl = box(ov, 80, 90, 640, 300, bg=S, r=20)
        pnl.add_flag(lv.OBJ_FLAG.CLICKABLE)    # taps inside the panel don't close it
        title = text(pnl, '', 24, 18, 22, 'b', width=592)
        title_text = None
        material = None
        choices = Region(pnl, 21, 67, 598, 136)

        def draw_choices(parent, gates, selected, want):
            bw = (592 - 8 * (len(gates) - 1)) // len(gates)
            for i, g in enumerate(gates):
                o = box(parent, 3 + i * (bw + 8), 3, bw, 130, bg=S2 if g['ok'] else 0x15171b, r=16,
                        outline=PRI if i == selected else None)
                spool(o, (bw - 52) // 2, 12, 52, g['c'] if g['ok'] else None, empty=not g['ok'])
                text(o, 'Slot %d' % (i + 1), 0, 72, 18, 's', TX if g['ok'] else TX3, width=bw, align='center')
                text(o, g['mat'] if g['ok'] else 'empty', 0, 98, 18, 'm',
                     (OK if mat_ok(want, g['mat']) else WARN) if g['ok'] else TX3, width=bw, align='center')
                if g['ok']:
                    tap(o, lambda i=i: self.choose_slot(path, tool, i, close), S3)

        def refresh():
            nonlocal title_text, material
            present = path == self.start_file and any(f['path'] == path for f in self.moon.files)
            m = self.meta(path) if present else None
            rows = self.plan(path, m) if m is not None else []
            cur = next((r for r in rows if r['t'] == tool), None)
            if cur is None:
                self.close_overlay()
                return True
            want = cur['want']
            heading = 'Which slot feeds %s %s?' % (color_name(cur['color']), want or 'this filament')
            if heading != title_text:
                title.set_text(heading)
                title_text = heading
            if want != material:
                choices.key = None
                material = want
            gates = self.gates()
            return choices.update((gates, cur['g']), draw_choices, gates, cur['g'], want)

        self.overlay_update = refresh
        button(pnl, 24, 216, 592, 64, 'Close', 's2', cb=close)
        refresh()
        if self.overlay is ov:
            ov.update_layout()

    def choose_slot(self, path, tool, slot, close):
        gates = self.gates()
        if path != self.start_file or slot >= len(gates) or not gates[slot]['ok']:
            self.render()
            return
        self.overrides[path] = {**self.overrides.get(path, {}), tool: slot}
        close()
        self.render()

    def start_print(self, p, rows):
        if self.printing() or self.pending_kind():
            return
        m = self.meta(p)
        if not any(f['path'] == p for f in self.moon.files) or m is None or self.plan(p, m) != rows:
            self.render()
            return
        ttg = self.ttg()
        n = len(self.gates())
        ttg = (ttg + list(range(len(ttg), n)))[:max(n, len(ttg))]
        for r in rows:
            if r['g'] is not None and r['t'] < len(ttg):
                ttg[r['t']] = r['g']
        self.browse = False
        self.tab = 'home'
        self.started_file = p
        self.act('start', filename=p, ttg=ttg, what='Starting the print')

    def delete_file(self, p):
        if self.printing() and self.cur_file() == p:
            self.moon.notice = ('That file is printing right now.', True, time.monotonic())
            return
        self.moon.send('delete', path=p, what='Delete', done='Deleted %s' % short_name(p))
        self.overrides.pop(p, None)
        self.nav('files')

    def scr_filament(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, 'Filament')
        strip = Region(self.scr, x0 - 3, 63, w + 6, 232)
        tiles = []
        selected = None
        detail = Region(self.scr, x0, 302, w // 2 + 42, 54)
        dl = text(self.scr, '', x0 + w // 2 + 10, 302, 18, 's', TX2, width=w // 2 - 10, align='right')
        y, bw = H - 16 - 72, (w - 16) // 3
        feed = Region(self.scr, x0, y, 2 * bw + 8, 72)
        dry = Region(self.scr, x0 + 2 * (bw + 8), y, bw, 72)

        def refresh():
            nonlocal selected
            gs = self.gates()
            n = len(gs)
            tw = (w - 8 * (n - 1)) // n
            act, printing = self.active_gate(), self.printing()
            changed = False
            if n != len(tiles):
                delete_widgets(strip.obj, children_only=True)
                tiles.clear()
                for i in range(n):
                    tile = Region(strip.obj, 3 + i * (tw + 8), 3, tw, 226)
                    o = tile.obj
                    set_fill(o, S)
                    o.set_style_radius(16, 0)
                    o.set_style_outline_color(lv.color_hex(TX), 0)
                    o.set_style_outline_width(3, 0)
                    o.set_style_outline_opa(0, 0)
                    tap(o, lambda i=i: (setattr(self, 'sel_slot', i), self.render()), S2)
                    tiles.append(tile)
                selected = None
                changed = True
            slot = self.sel_slot = max(0, min(self.sel_slot, n - 1))
            if selected != slot:
                if selected is not None:
                    tiles[selected].obj.set_style_outline_opa(0, 0)
                tiles[slot].obj.set_style_outline_opa(255, 0)
                selected = slot
                changed = True
            for i, g in enumerate(gs):
                here = g['ok'] and act == i
                changed = tiles[i].update((g, here, here and printing), self.filament_tile, i, tw, g, here, printing) or changed
            g = gs[slot]
            changed = detail.update((slot, g), self.filament_detail, w, slot, g) or changed
            busy = self.moon.busy.get('filament')
            changed = feed.update((printing, busy, g['ok'], act, act == slot),
                                  self.filament_buttons, bw, printing, busy, g['ok'], act, slot) or changed
            drying = self.dryer()['on']
            dbusy = self.moon.busy.get('dryer')
            changed = dry.update((drying, dbusy, bool(self.dry_started), gs),
                                 self.dryer_button, bw, drying, dbusy) or changed
            return changed

        def live():
            d = self.dryer()
            if not d['on']:
                self.setx('dry', dl, 'Dryer off')
                return
            # The ACE normally only reports status + target on this unit.
            status = 'Drying at %d°' % d['target']
            ds = self.dry_started
            now = time.time()
            if d['left'] > 0:
                status += ' · %s left' % dur(d['left'] * 60)
            elif ds and now - ds[0] < ds[1] * 60:
                status += ' · %s left' % dur(ds[1] * 60 - (now - ds[0]))
            self.setx('dry', dl, status)

        self.current.parts.append(refresh)
        self.upd.append(live)

    def filament_tile(self, parent, i, tw, g, here, printing):
        text(parent, str(i + 1), 14, 10, 18, 'b', TX3)
        if g['ok']:
            spool(parent, (tw - 88) // 2, 30, 88, g['c'])
            text(parent, g['mat'], 0, 128, 26, 'b', width=tw, align='center')
            text(parent, color_name(g['c']), 0, 162, 18, 'm', TX2, width=tw, align='center')
            text(parent, ('Feeding' if printing else 'In toolhead') if here else 'Ready', 0, 190, 18, 's',
                 accent(g['c']) if here else TX3, width=tw, align='center')
        else:
            spool(parent, (tw - 88) // 2, 30, 88, 0, empty=True)
            text(parent, 'Empty', 0, 128, 26, 'b', TX3, width=tw, align='center')
            text(parent, 'put a spool in', 0, 162, 18, 'm', TX3, width=tw, align='center')

    def filament_detail(self, parent, w, slot, g):
        title = 'Slot %d · %s %s' % (slot + 1, color_name(g['c']), g['mat']) if g['ok'] else 'Slot %d · empty' % (slot + 1)
        text(parent, title, 2, 0, 20, 'b', width=w // 2)
        text(parent, ('Color #%06X' % g['c']) if g['ok'] else 'Put a spool in this slot.',
             2, 28, 18, 'm', TX2, width=w // 2 + 40)

    def filament_buttons(self, parent, bw, printing, busy, loaded, act, slot):
        if printing:
            button(parent, 0, 0, 2 * bw + 8, 72, 'Load / unload after the print', 'dim')
        elif busy:
            button(parent, 0, 0, 2 * bw + 8, 72, busy + '…', 'dim', sub='heats the nozzle; takes a minute or two')
        else:
            if not loaded:
                button(parent, 0, 0, bw, 72, 'Load', 'dim', IC['load'], sub='slot is empty')
            elif act == slot:
                button(parent, 0, 0, bw, 72, 'Load', 'dim', IC['load'], sub='already loaded')
            else:
                button(parent, 0, 0, bw, 72, 'Load', 'n', IC['load'], sub='heats nozzle',
                       cb=lambda: self.filament_op(self.sel_slot))
            if act is None:
                button(parent, bw + 8, 0, bw, 72, 'Unload', 'dim', IC['unload'], sub='nothing loaded')
            else:
                button(parent, bw + 8, 0, bw, 72, 'Unload', 'n', IC['unload'], sub='slot %d to the ACE' % (act + 1),
                       cb=lambda: self.filament_op(None))

    def dryer_button(self, parent, bw, drying, busy):
        if busy:
            button(parent, 0, 0, bw, 72, 'Starting…' if self.dry_started else 'Stopping…', 'dim', IC['heat'])
        elif drying:
            button(parent, 0, 0, bw, 72, 'Stop drying', 'n', IC['heat'], cb=lambda: self.dry(False))
        else:
            temp, mats = self.dry_temp()
            button(parent, 0, 0, bw, 72, 'Dry 4 h', 'n', IC['heat'], sub='%d° · %s' % (temp, mats),
                   cb=lambda: self.dry(True, temp))

    def dry_temp(self):
        """One dryer heats the whole box: use the lowest temperature that's safe for every loaded spool."""
        def t(m):
            m = mat_key(m)
            return 55 if m.startswith('PETG') else 65 if m.startswith(('ABS', 'ASA')) else 50 if m.startswith('TPU') else 45
        mats = list(dict.fromkeys(mat_key(g['mat']) for g in self.gates() if g['ok'] and mat_key(g['mat']) not in ('', '?')))
        if not mats:
            return 45, 'PLA'
        return min(t(m) for m in mats), '+'.join(mats[:3])

    def dry(self, on, temp=45):
        if on:
            self.dry_started = (time.time(), 240)
            self.moon.send('dryer', on=True, script='MMU_DRYER_START UNIT=0 DURATION=240 TEMP=%d' % temp, tag='dryer',
                           what='Starting the dryer', done='Dryer on: %d° for 4 h' % temp)
        else:
            self.dry_started = None
            self.moon.send('dryer', on=False, script='MMU_DRYER_STOP UNIT=0', tag='dryer', what='Stopping the dryer',
                           done='Dryer stopped')
        self.render()

    def filament_op(self, gate):
        if self.printing() or self.moon.busy.get('filament'):
            return
        _, tt = self.heater('extruder')
        what = ('Loading slot %d' % (gate + 1)) if gate is not None else 'Unloading'
        # it heats the nozzle by itself; if the nozzle was off, turn it off again afterwards
        self.moon.send('filament', gate=gate, cool=not tt, tag='filament', what=what,
                       done=('Slot %d loaded' % (gate + 1)) if gate is not None else 'Filament unloaded')
        self.render()

    def scr_controls(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, 'Controls')
        tabs = {}
        for i, (k, lab, ic) in enumerate((('heat', 'Temperature', IC['heat']), ('move', 'Move', IC['move']))):
            b = box(self.scr, x0 + i * 196, 62, 188, 52, bg=S, r=14)
            glyph = icon(b, ic, 16, 12, 26, TX3)
            label = text(b, lab, 52, 14, 19, 's', TX3)
            tap(b, (lambda k=k: (setattr(self, 'ctl_tab', k), self.render())), S2, ext=6)
            tabs[k] = b, glyph, label

        heat = box(self.scr, x0, 122, w, H - 122)
        move = Region(self.scr, x0, 122, w, H - 122)
        self.controls_heat(heat, w)
        shown = None

        def refresh():
            nonlocal shown
            changed = shown != self.ctl_tab
            if changed:
                shown = self.ctl_tab
                for name, (b, glyph, label) in tabs.items():
                    on = name == shown
                    set_fill(b, S3 if on else S)
                    color = lv.color_hex(TX if on else TX3)
                    glyph.set_style_text_color(color, 0)
                    label.set_style_text_color(color, 0)
                if shown == 'heat':
                    heat.remove_flag(lv.OBJ_FLAG.HIDDEN)
                    move.obj.add_flag(lv.OBJ_FLAG.HIDDEN)
                else:
                    heat.add_flag(lv.OBJ_FLAG.HIDDEN)
                    move.obj.remove_flag(lv.OBJ_FLAG.HIDDEN)
            if shown == 'move':
                printing, busy = self.printing(), bool(self.moon.busy.get('move'))
                homed = self.homed() if not printing and not busy else ''
                changed = move.update((printing, busy, homed), self.controls_move, w, printing, busy, homed) or changed
            return changed

        self.current.parts.append(refresh)

    def controls_heat(self, parent, w):
        rows = [('extruder', 'Nozzle', [('Off', 0), ('PLA 220', 220), ('PETG 250', 250)], 'M104 S%d', 300),
                ('heater_bed', 'Bed', [('Off', 0), ('PLA 60', 60), ('PETG 80', 80)], 'M140 S%d', 110)]
        presets = []
        for k, (obj, name, pre, cmd, cap) in enumerate(rows):
            y = 4 + k * 172
            text(parent, name, 2, y, 18, 'm', TX3)
            cur = text(parent, '', 0, y + 20, 56, 'x')
            stl = text(parent, '', 2, y + 92, 18, 'm', TX2, width=200)
            rx, rw = 214, w - 214
            button(parent, rx, y, 84, 72, '−', cb=(lambda obj=obj, cmd=cmd, cap=cap: self.bump(obj, cmd, -5, cap)), size=34)
            tg = text(parent, '', rx + 90, y + 10, 34, 'b', width=rw - 180, align='center')
            text(parent, 'target', rx + 90, y + 50, 18, 'm', TX3, width=rw - 180, align='center')
            button(parent, rx + rw - 84, y, 84, 72, '+',
                   cb=(lambda obj=obj, cmd=cmd, cap=cap: self.bump(obj, cmd, 5, cap)), size=34)
            presets.append((Region(parent, rx, y + 80, rw, 64), obj, pre, cmd))
            ck, tk, sk = 'c%d' % k, 't%d' % k, 's%d' % k

            def live(obj=obj, cur=cur, stl=stl, tg=tg, ck=ck, tk=tk, sk=sk):
                if self.ctl_tab != 'heat':
                    return
                t, tt = self.heater(obj)
                self.set_formatted(ck, cur, round(t), '%d°')
                if tt:
                    self.set_formatted(tk, tg, int(tt), '%d°')
                else:
                    self.setx(tk, tg, 'Off')
                s = 'off' if not tt else ('holding' if abs(t - tt) < 3 else ('heating' if t < tt else 'cooling'))
                self.setx(sk, stl, s)
            self.upd.append(live)

        box(parent, 0, 168, w, 2, bg=0x15171b)
        note = text(parent, 'Presets are locked while printing; −/+ still adjust.', 2, H - 26 - 122, 18, 'm', TX3, width=w)
        note.add_flag(lv.OBJ_FLAG.HIDDEN)
        last_printing = None

        def refresh():
            nonlocal last_printing
            if self.ctl_tab != 'heat':
                return False
            printing = self.printing()
            if printing == last_printing:
                return False
            for region, obj, pre, cmd in presets:
                region.update(printing, self.controls_presets, (rw - 16) // 3, printing, obj, pre, cmd)
            if printing:
                note.remove_flag(lv.OBJ_FLAG.HIDDEN)
            else:
                note.add_flag(lv.OBJ_FLAG.HIDDEN)
            last_printing = printing
            return True

        self.current.parts.append(refresh)

    def controls_presets(self, parent, w, printing, obj, presets, cmd):
        for j, (lab, v) in enumerate(presets):
            button(parent, j * (w + 8), 0, w, 64, lab, 'dim' if printing else 'n', size=18,
                   cb=lambda v=v: self.set_target(obj, cmd, v) if not self.printing() else None)

    def set_target(self, obj, cmd, v):
        self.targets[obj] = (v, time.monotonic())
        self.moon.send('gcode', script=cmd % v, what='Temperature')

    def bump(self, obj, cmd, d, cap):
        _, tt = self.heater(obj)
        if tt <= 0:
            if d < 0:
                return            # "−" at Off does nothing
            tt = 200 if obj == 'extruder' else 55
        else:
            tt = max(0, tt + d)
            if tt < (170 if obj == 'extruder' else 40) and d < 0:
                tt = 0 if not self.printing() else tt + -d   # stepping below a useful temp means Off (never mid-print)
        self.set_target(obj, cmd, int(min(tt, cap)))

    def controls_move(self, parent, w, printing, busy, homed):
        if printing:
            text(parent, 'Moving is off during a print.', 2, 28, 22, 'b')
            text(parent, 'Jogging a paused print would ruin it. Moves come back when the print ends.', 2, 60, 18,
                 'm', TX2, width=w)
            return
        if busy:
            text(parent, 'Homing…', 2, 28, 22, 'b')
            text(parent, 'The moves come back when it finishes.', 2, 60, 18, 'm', TX2, width=w)
            return
        bw = (w - 16) // 3
        button(parent, 0, 4, bw, 72, 'Home all', 'n', IC['home'], sub='X Y Z',
               cb=lambda: self.move_command(script='G28', timeout=180, long=True, tag='move', what='Homing', done='Homed'))
        button(parent, bw + 8, 4, bw, 72, 'Motors off', 'n', IC['power'],
               cb=lambda: self.move_command(script='M84', what='Motors off', done='Motors off'))
        text(parent, ('Homed: %s' % homed.upper()) if homed else 'Not homed', 2 * (bw + 8) + 6, 18, 20, 's',
             TX if homed else WARN, width=bw)
        text(parent, 'home first to move' if not homed else 'steps in mm', 2 * (bw + 8) + 6, 44, 18, 'm', TX3, width=bw)
        for i, (ax, lab, feed) in enumerate((('X', 'X', 6000), ('Y', 'Y', 6000), ('Z', 'Z  bed', 600))):
            y = 92 + i * 86
            enabled = ax.lower() in homed
            text(parent, lab, 2, y + 20, 22, 'b', TX if enabled else TX3, width=96)
            sw = (w - 108 - 24) // 4
            for j, s in enumerate((-10, -1, 1, 10)):
                button(parent, 108 + j * (sw + 8), y, sw, 72, '%+d' % s, 'n' if enabled else 'dim', size=22,
                       cb=lambda ax=ax, s=s, feed=feed: self.move_command(
                           ax, scripts=['G91', 'G1 %s%d F%d' % (ax, s, feed)], after=['G90'], what='Move'))

    def move_command(self, axis=None, **command):
        if not self.printing() and not self.moon.busy.get('move') and (axis is None or axis.lower() in self.homed()):
            self.moon.send('gcode', **command)

    def scr_settings(self):
        self.rail()
        x0, w = RAIL_W + 18, W - RAIL_W - 36
        self.topbar(x0, 'Settings')
        try:
            rk = os.path.basename(os.path.realpath('/useremain/rinkhals/.current'))
            with open('/useremain/dev/version') as f:
                fw = f.read().strip()
        except Exception:
            rk, fw = '?', '?'
        cw = (w - 8) // 2
        self.settings_row(self.scr, x0, 66, cw, IC['info'], 'Kobra S1 Combo', 'Firmware %s' % fw)
        self.settings_row(self.scr, x0 + cw + 8, 66, cw, IC['settings'], 'Rinkhals', rk)
        wifi = Region(self.scr, x0, 150, cw, 76)
        ace = Region(self.scr, x0 + cw + 8, 150, cw, 76)
        text(self.scr, "Screen app v2. Anycubic's screen is paused underneath, not removed.", x0 + 2, 248, 18, 'm', TX3, width=w)
        text(self.scr, '"Anycubic screen" restarts the printer once into the stock screen.', x0 + 2, 274, 18, 'm', TX3, width=w)
        y, bw = H - 16 - 72, (w - 16) // 3
        button(self.scr, x0, y, bw, 72, 'Restart screen', 'n', IC['restart'], cb=lambda: os._exit(3), size=18)
        system = Region(self.scr, x0 + bw + 8, y, 2 * bw + 8, 72)

        def refresh():
            net = self.moon.net
            ssid = net.get('ssid') or 'Wi-Fi'
            address = net.get('ip') or 'not connected'
            signal = self.signal_word()
            changed = wifi.update((ssid, address, signal), self.settings_row, 0, 0, cw, IC['wifi'], ssid,
                                  address + (' · ' + signal if signal else ''))
            gates = self.gates()
            n, loaded = len(gates), sum(g['ok'] for g in gates)
            changed = ace.update((n, loaded), self.settings_row, 0, 0, cw, IC['spool'], 'ACE Pro',
                                 '%d slots · %d loaded' % (n, loaded)) or changed
            printing = self.printing()
            return system.update(printing, self.settings_actions, bw, printing) or changed

        self.current.parts.append(refresh)

    def settings_row(self, parent, x, y, w, ic, title, detail):
        o = box(parent, x, y, w, 76, r=16, border=S2, bw=2)
        icon(o, ic, 16, 24, 26, TX2)
        text(o, title, 56, 12, 20, 's', width=w - 66)
        text(o, detail, 56, 40, 18, 'm', TX2, width=w - 66)

    def settings_actions(self, parent, bw, printing):
        if printing:
            button(parent, 0, 0, bw, 72, 'Anycubic screen', 'dim', IC['back'], sub='after the print', size=18)
            button(parent, bw + 8, 0, bw, 72, 'Reboot', 'dim', IC['power'], sub='after the print', size=18)
        else:
            button(parent, 0, 0, bw, 72, 'Anycubic screen', 'n', IC['back'], sub='Hold · restarts',
                   on_hold=self.to_stock, size=18)
            button(parent, bw + 8, 0, bw, 72, 'Reboot', 'dng', IC['power'], sub='Hold 1 s',
                   on_hold=self.reboot, size=18)

    def to_stock(self, force=False):
        """Anycubic's UI can't redraw after being paused, so hand back by restarting once without us."""
        if self.printing() and not force:
            return
        open(SKIP_ONCE, 'w').close()
        os.system('sync; reboot')

    def reboot(self, force=False):
        if self.printing() and not force:
            return
        os.system('sync; reboot')

    # ---------------------------------------------------------------- printing family (full width)
    def _feed_color(self):
        g = self.active_gate()
        gs = self.gates()
        if g is not None and g < len(gs) and gs[g]['ok']:
            return gs[g]['c']
        tools = (self.meta(self.cur_file()) or {}).get('tools') or []
        return tools[0]['color'] if tools else None

    def progress(self):
        st = self.st()
        p = num((st.get('virtual_sdcard') or {}).get('progress')) or num((st.get('display_status') or {}).get('progress'))
        return max(0.0, min(1.0, p))

    def time_left(self):
        st = self.st()
        ps = st.get('print_stats') or {}
        el = num(ps.get('print_duration'))
        p = self.progress()
        est = num((self.meta(self.cur_file()) or {}).get('time'))
        if est and p > 0:
            ratio = min(2.0, max(.5, el / (est * p))) if p > .05 and el > 60 else 1.0
            return est * (1 - p) * ratio
        if p > .02:
            return el / p * (1 - p)
        return est - el if est else 0

    def cur_file(self):
        fn = (self.st().get('print_stats') or {}).get('filename') or ''
        if '.3mf_temp/' not in fn:
            return fn
        files = self.moon.files
        if fn != self._file_key or files is not self._file_source:
            base = fn.split('.3mf_temp/')[0] + '.3mf'
            name = os.path.basename(base)
            match = None
            for f in files:
                path = f['path']
                if path == base:
                    match = base
                    break
                if match is None and os.path.basename(path) == name:
                    match = path
            self._file_key, self._file_source, self._current_file = fn, files, match or fn
        return self._current_file

    def pause_reason(self):
        st = self.st()
        r = ((st.get('mmu') or {}).get('reason_for_pause') or '').strip()
        return r or ((st.get('print_stats') or {}).get('message') or '').strip()

    def back_to_print(self):
        self.browse = False
        self.render()

    def menu_pill(self, x, y):
        pill(self.scr, x, y, 120, 'Menu', IC['menu'], cb=lambda: (setattr(self, 'browse', True), setattr(self, 'tab', 'home'), self.render()))

    def scr_print(self):
        self.topbar(20, None, left=self.menu_pill, full=True)
        title = Region(self.scr, 20, 75, 500, 28)
        hero = text(self.scr, '', 14, 100, 120, 'x', TX, ls=-5)
        run_sub = text(self.scr, '', 20, 246, 22, 'm', TX2, width=500)
        pause_sub = text(self.scr, '', 20, 240, 20, 'm', WARN, width=500, lines=2)
        pause_sub.add_flag(lv.OBJ_FLAG.HIDDEN)
        text(self.scr, 'Filament', 540, 170, 18, 'm', TX3)
        filament = Region(self.scr, 540, 198, 250, 59)
        lay = text(self.scr, '', 20, 296, 20, 'm', TX2, width=400)
        pct = text(self.scr, '', 580, 296, 20, 'b', TX, width=200, align='right')
        holder = box(self.scr, 20, 326, 760, 34)
        fill, marker = bar(holder, 0, 6, 760, 22, SILVER)
        primary = Region(self.scr, 20, 390, 207, 72)
        feed = Region(self.scr, 235, 390, 199, 72)
        tune = button(self.scr, 442, 390, 176, 72, 'Tune', 'n', IC['tune'], sub='Speed 100%', cb=self.tune)
        stop = Region(self.scr, 626, 390, 154, 72)
        paused, color, last_progress = False, SILVER, 0.0
        fill_width, marker_x = 22, 0
        speed = 100
        eta_minute = None
        eta = ''

        def refresh():
            nonlocal paused, color
            fn = self.cur_file()
            now_paused = self.pstate() == 'paused'
            pk = self.frame_pending
            fc = self._feed_color()
            acc = WARN if now_paused else accent(fc)
            g, slots = self.active_gate(), self.gates()
            slot = slots[g] if g is not None and g < len(slots) and slots[g]['ok'] else None
            changed = title.update((fn, now_paused, acc), self.print_title, fn, now_paused, acc)
            if now_paused != paused:
                paused = now_paused
                hero.set_style_text_color(lv.color_hex(0x5d636b if paused else TX), 0)
                visible, hidden = (pause_sub, run_sub) if paused else (run_sub, pause_sub)
                visible.remove_flag(lv.OBJ_FLAG.HIDDEN)
                hidden.add_flag(lv.OBJ_FLAG.HIDDEN)
            if color != acc:
                set_fill(fill, acc)
                color = acc
            changed = filament.update((g, slot, fc), self.print_filament, g, slot, fc) or changed
            changed = primary.update((pk, paused), self.print_primary, pk, paused) or changed
            changed = feed.update((g, fc), self.print_feed_button, g, fc) or changed
            changed = stop.update(pk == 'cancel', self.print_stop, pk == 'cancel') or changed
            return changed

        def live():
            nonlocal last_progress, fill_width, marker_x, speed, eta_minute, eta
            st = self.st()
            ps = st.get('print_stats') or {}
            p = self.progress()
            info = ps.get('info') or {}
            cl, tl_ = int(num(info.get('current_layer'))), int(num(info.get('total_layer')))
            e = st.get('extruder') or {}
            b = st.get('heater_bed') or {}
            et, ett, bt, btt = num(e.get('temperature')), num(e.get('target')), num(b.get('temperature')), num(b.get('target'))
            heating = (btt and bt < btt - 3) or (ett and et < ett - 3)
            # No layer info: only show Starting while heating or during the first four minutes.
            starting = cl == 0 and p < .01 and not paused and (tl_ > 0 or heating or num(ps.get('print_duration')) < 240)
            if starting:
                self.setx('hero', hero, 'Starting')
                if btt and bt < btt - 3:
                    sub = 'Heating the bed %d° → %d°' % (bt, btt)
                elif ett and et < ett - 3:
                    sub = 'Heating the nozzle %d° → %d°' % (et, ett)
                else:
                    sub = 'Leveling and loading filament'
            else:
                left = self.time_left()
                self.setx('hero', hero, dur(left))
                if paused:
                    r = self.pause_reason()
                    if r:
                        self.set_formatted('pause_sub', pause_sub, r, 'Paused: %s')
                    else:
                        self.setx('pause_sub', pause_sub, 'left once resumed')
                else:
                    done_at = time.time() + left
                    minute = int(done_at) // 60
                    if minute != eta_minute:
                        eta_minute, eta = minute, 'left · done ' + clock(done_at)
                    sub = eta
            if not paused:
                self.setx('run_sub', run_sub, sub)
            if tl_:
                pair = self.cache.get('layers')
                if not isinstance(pair, tuple) or pair[0] != cl or pair[1] != tl_:
                    self.set_formatted('layers', lay, (cl, tl_), 'Layer %d / %d')
            else:
                self.setx('layers', lay, 'Preparing…' if starting else '')
            self.set_formatted('pct', pct, int(p * 100), '%d%%')
            sf = num((st.get('gcode_move') or {}).get('speed_factor'), 1.0) or 1.0
            percent = round(sf * 100)
            if speed != percent:
                tune.subtitle.set_text('Speed %d%%' % percent)
                speed = percent
            if abs(last_progress - p) >= .004 or (p in (0, 1) and p != last_progress):
                width = int(760 * p)
                new_fill = max(22, width)
                new_marker = max(0, min(756, width - 2))
                if new_fill != fill_width:
                    fill.set_width(new_fill)
                    fill_width = new_fill
                if new_marker != marker_x:
                    marker.set_x(new_marker)
                    marker_x = new_marker
                last_progress = p

        self.current.parts.append(refresh)
        self.upd.append(live)

    def print_title(self, parent, fn, paused, color):
        text(parent, 'PAUSED' if paused else 'PRINTING', 0, 1, 18, 'b', color, ls=1)
        x = 90 if paused else 112
        text(parent, short_name(fn), x, 0, 20, 's', TX2, width=500 - x)

    def print_filament(self, parent, gate, slot, color):
        if slot:
            spool(parent, 0, 0, 56, slot['c'])
            text(parent, '%s %s' % (color_name(slot['c']), slot['mat']), 70, 0, 24, 'x', width=180)
            text(parent, 'Slot %d' % (gate + 1), 70, 34, 18, 'm', TX2)
        elif color is not None:
            spool(parent, 0, 0, 56, color)
            text(parent, color_name(color), 70, 0, 24, 'x', width=180)
            text(parent, 'waiting for the ACE', 70, 34, 18, 'm', TX2, width=180)

    def print_primary(self, parent, kind, paused):
        if kind in PENDING_LABELS:
            button(parent, 0, 0, 207, 72, PENDING_LABELS[kind], 'dim')
        elif paused:
            button(parent, 0, 0, 207, 72, 'Resume', 'pri', IC['play'], cb=lambda: self.act('resume', what='Resume'))
        else:
            button(parent, 0, 0, 207, 72, 'Pause', 'pri', IC['pause'], cb=lambda: self.act('pause', what='Pause'))

    def print_feed_button(self, parent, gate, color):
        gsub = ('Slot %d' % (gate + 1)) if gate is not None else 'ACE Pro'
        button(parent, 0, 0, 199, 72, 'Filament', 'n',
               (lambda o, x, y: spool(o, x, y, 30, color)) if color is not None else IC['spool'], sub=gsub,
               cb=lambda: (setattr(self, 'browse', True), self.nav('filament')))

    def print_stop(self, parent, stopping):
        if stopping:
            button(parent, 0, 0, 154, 72, 'Stop', 'dim', IC['stop'], sub='stopping')
        else:
            button(parent, 0, 0, 154, 72, 'Stop', 'dng', IC['stop'], sub='Hold 1 s',
                   on_hold=lambda: self.act('cancel', what='Stop'))

    def tune(self):
        ov, close = self.open_overlay()
        pnl = box(ov, 100, 110, 600, 260, bg=S, r=20)
        pnl.add_flag(lv.OBJ_FLAG.CLICKABLE)
        text(pnl, 'Print speed', 24, 20, 22, 'b')
        presets = [(v, Region(pnl, 24 + i * 112, 70, 104, 72)) for i, v in enumerate((50, 75, 100, 125, 150))]

        def draw(parent, v, selected):
            button(parent, 0, 0, 104, 72, '%d%%' % v, 'pri' if selected else 's2', size=20,
                   cb=lambda: (self.moon.send('gcode', script='M220 S%d' % v, what='Speed'), close()))

        def refresh():
            factor = (self.st().get('gcode_move') or EMPTY).get('speed_factor')
            sf = round(num(factor, 1.0) * 100)
            changed = False
            for v, region in presets:
                selected = v == sf
                changed = region.update(selected, draw, v, selected) or changed
            return changed

        self.overlay_update = refresh
        refresh()
        button(pnl, 24, 166, 552, 66, 'Close', 's2', cb=close)
        ov.update_layout()

    def scr_done(self):
        self.topbar(20, None, left=self.menu_pill_done, full=True)
        thumb = Region(self.scr, 20, 150, 230, 110)
        title = Region(self.scr, 278, 91, 510, 28)
        elapsed = text(self.scr, '', 272, 118, 84, 'x', ls=-3)
        detail = text(self.scr, '', 278, 226, 20, 'm', TX2, width=500)
        bed = text(self.scr, '', 278, 276, 20, 's', TX, width=500)
        again = Region(self.scr, 20, 390, 330, 72)
        button(self.scr, 358, 390, 207, 72, 'Files', 'n', IC['folder'], cb=lambda: (self._dismiss_done(), self.nav('files')))
        button(self.scr, 573, 390, 207, 72, 'Home', 'n', IC['home'], cb=lambda: (self._dismiss_done(), self.nav('home')))

        def draw_again(parent, fn):
            button(parent, 0, 0, 330, 72, 'Print again', 'pri', IC['again'],
                   cb=lambda: (self._dismiss_done(), self.open_start(fn)))

        def draw_title(parent, fn, ok):
            text(parent, 'DONE' if ok else 'STOPPED', 0, 1, 18, 'b', OK if ok else TX2, ls=1)
            text(parent, short_name(fn), 80 if ok else 110, 0, 20, 'm', TX2, width=400)

        def refresh():
            lp = self.last_print or {}
            fn = lp.get('file') or ''
            ok = lp.get('result') == 'complete'
            m = self.meta(fn)
            changed = thumb.update(m, thumb_box, 0, 0, 230, 110, m)
            changed = title.update((fn, ok), draw_title, fn, ok) or changed
            changed = again.update(fn, draw_again, fn) or changed
            self.setx('done_elapsed', elapsed, dur(lp.get('duration') or 0))
            if not ok:
                d = 'Stopped at %d%%' % (num(lp.get('progress')) * 100)
            elif m and m.get('weight'):
                d = '%d g' % round(num(m['weight']))
            else:
                d = 'Finished at ' + clock(lp.get('end'))
            self.setx('done_detail', detail, d)
            return changed

        def live():
            b = num((self.st().get('heater_bed') or {}).get('temperature'))
            self.setx('bed', bed, ('Bed %d° · cool enough to remove' % b) if b < 36 else ('Bed %d° → 35° to remove' % b))

        self.current.parts.append(refresh)
        self.upd.append(live)

    def menu_pill_done(self, x, y):
        pill(self.scr, x, y, 120, 'Menu', IC['menu'], cb=lambda: (self._dismiss_done(), self.nav('home')))

    def _dismiss_done(self):
        self.done_seen = self.print_seq

    # ---------------------------------------------------------------- system screens
    def scr_offline(self):
        spool(self.scr, 272, 120, 52, SILVER)
        text(self.scr, 'Kobra S1', 338, 126, 40, 'x')
        headline = text(self.scr, '', 0, 200, 22, 's', TX, width=W, align='center')
        detail = text(self.scr, '', 60, 236, 18, 'm', TX3, width=W - 120, align='center', lines=2)
        ip = text(self.scr, '', 0, 300, 18, 'm', TX2, width=W, align='center')
        actions = Region(self.scr, 20, 390, 760, 72)

        def refresh():
            booting = self.booting()
            was = (self.moon.last_online.get('print_stats') or {}).get('state') in ACTIVE
            self.setx('offline_headline', headline, 'Starting up…' if booting else 'Connecting to the printer…')
            if booting:
                msg = 'The printer firmware is getting ready.'
            elif was:
                msg = 'A print was running. It keeps going on its own; controls come back with the connection.'
            else:
                msg = "Moonraker isn't answering. This usually clears within a minute."
            self.setx('offline_detail', detail, msg)
            long = self.offline_long()
            address = self.moon.net.get('ip')
            sub = (('Printer address: %s' % address) if address else 'Wi-Fi: not connected') if long else ''
            self.setx('offline_ip', ip, sub)
            return actions.update((long, long and was), self.offline_actions, long, was)

        self.current.parts.append(refresh)

    def offline_actions(self, parent, show, was):
        if show:
            button(parent, 0, 0, 240, 72, 'Restart screen', 'n', IC['restart'], cb=lambda: os._exit(3), size=18)
            button(parent, 248, 0, 252, 72, 'Anycubic screen', 'n', IC['back'],
                   sub='Hold · stops a print' if was else 'Hold · restarts', on_hold=lambda: self.to_stock(force=True), size=18)
            button(parent, 508, 0, 252, 72, 'Reboot', 'dng', IC['power'],
                   sub='Hold · stops a print' if was else 'Hold 1 s', on_hold=lambda: self.reboot(force=True), size=18)

    def scr_error(self):
        self.topbar(20, None, left=lambda x, y: None, full=True)
        title = Region(self.scr, 20, 79, 760, 82)
        message = text(self.scr, '', 20, 166, 20, 'm', TX2)
        message.set_width(760)
        message.set_long_mode(lv.LABEL_LONG_MODE.WRAP)
        actions = Region(self.scr, 20, 390, 760, 72)

        def refresh():
            wh = self.st().get('webhooks') or {}
            firmware = wh.get('state') not in (None, 'ready')
            fn = (self.last_print or {}).get('file') if not firmware else None
            changed = title.update((firmware, fn), self.error_title, firmware, fn)
            msg = self.err_msg()
            if self.cache.get('error_msg') != msg:
                self.cache['error_msg'] = msg
                message.set_text(msg[:600])
                weight = 'cjk' if any(ord(ch) > 0x2E7F for ch in msg) else 'm'
                if self.cache.get('error_weight', 'm') != weight:
                    self.cache['error_weight'] = weight
                    message.set_style_text_font(font(20, weight), 0)
            return actions.update(firmware, self.error_actions, firmware) or changed

        self.current.parts.append(refresh)

    def error_title(self, parent, firmware, fn):
        text(parent, 'PRINTER STOPPED' if firmware else 'PRINT FAILED', 0, 1, 18, 'b', BAD, ls=1)
        if fn:
            text(parent, short_name(fn), 150, 0, 20, 's', TX2, width=560)
        text(parent, 'The printer needs attention' if firmware else 'The print stopped with an error', 0, 29, 40, 'x',
             width=760)

    def error_actions(self, parent, firmware):
        if firmware:
            button(parent, 0, 0, 360, 72, 'Restart firmware', 'pri', IC['restart'],
                   cb=lambda: self.moon.send('firmware_restart', what='Restart firmware', done='Firmware restarting…'))
            button(parent, 368, 0, 392, 72, 'Anycubic screen', 'n', IC['back'], sub='Hold · restarts',
                   on_hold=lambda: self.to_stock(force=True))
        else:
            button(parent, 0, 0, 360, 72, 'OK', 'pri', IC['check'],
                   cb=lambda: (setattr(self, 'err_seen', self.print_seq), self.go('home')))
            button(parent, 368, 0, 392, 72, 'Files', 'n', IC['folder'],
                   cb=lambda: (setattr(self, 'err_seen', self.print_seq), self.nav('files')))

    def run(self):
        while True:
            delay = lv.timer_handler()
            pipeline = self.motion.pipeline if self.motion is not None else None
            if self.motion is not None and self.motion.poll():
                if self.motion_pending is not None:
                    pending, self.motion_pending = self.motion_pending, None
                    pending()
                delay = 0
            self.input_events.wait(delay, pipeline, self.motion)


if __name__ == '__main__':
    try:
        with open('/tmp/kobra-ui-app.pid', 'w') as f:
            f.write(str(os.getpid()))
        App().run()
    except Exception:
        log.error(traceback.format_exc())
        raise
