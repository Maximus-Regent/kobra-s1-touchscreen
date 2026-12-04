"""Shared design tokens, drawing helpers and bounded glyph caches."""

from functools import cached_property, lru_cache
import logging
import os
import re
import time
from time import monotonic, perf_counter

import lvgl as lv


HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_STARTUP = os.environ.get('KOBRA_PROFILE_STARTUP') == '1'
HOTPATH_TUNING = os.environ.get('KOBRA_HOTPATH_TUNING') == '1'
log = logging.getLogger('ui')


def startup_event(event, uptime=None):
    # Linux CLOCK_MONOTONIC shares the boot origin with /proc/uptime during startup.
    log.info('[startup uptime=%.3f] %s', time.monotonic() if uptime is None else uptime, event)


W, H = 800, 480
CIRCLE = 0x7FFF

# ================================================================ DESIGN TOKENS (scratch/design/SPEC.md §1)
# colour: surfaces, darkest to lightest (flat fills only)
BG, WELL, S, S2, S3 = 0x000000, 0x111316, 0x1c1f24, 0x2a2e35, 0x363b43
# colour: text
TX, TX2, TX3, TXOFF = 0xffffff, 0xb9bec6, 0x8a9099, 0x5c626b
TX_DISABLED_SUB = 0x7e848d
# colour: actions
PRI, PRI_P, ONPRI, ONPRI2, DIM = 0xf2f3f5, 0xc8cbd0, 0x000000, 0x4a4f57, 0x15171b
# colour: status (reserved hues) + the light pill's sun + neutral accent
OK, WARN, BAD, BAD_S, LIGHT, SILVER = 0x4fd88a, 0xffc35a, 0xff4d64, 0x2b1419, 0xffd66b, 0xc9ced6
BAD_P = 0x401822  # Destructive pressed fill. Keep BAD text above 4.5:1.
HEAT = 0xff9038
DARK_RIM = 0x9aa0a8
DARK_BODY = 0x1a1b1e
QR_LIGHT = 0xf0f1f3
# spacing (4-px base) and the page grid
M, G, PAD = 16, 8, 16
RAIL_W = 104
X0 = RAIL_W + M                  # 120: browse content left edge
CW = W - X0 - M                  # 664: browse content width
FX, FW = M, W - 2 * M            # full-width screens: 16 .. 784
TOP_Y, TOP_H = 8, 48             # top bar row
BODY_Y = 72                      # first content row
ACT_Y, ACT_H = H - M - 72, 72    # 392: bottom action row
# radii (concentric) and strokes
R_DLG, R_CARD, R_CTL, R_IN = 20, 16, 12, 8
HAIR, SEL_W = 2, 3
# type scale: the only (size, weight) pairs the app creates (8 tiny_ttf instances)
T = {'hero': (120, 'x', -4), 'display': (56, 'x', -1), 'headline': (32, 'x', -1), 'title': (24, 'b', 0),
     'body_s': (20, 's', 0), 'body': (20, 'm', 0), 'label': (18, 's', 0), 'caption': (18, 'm', 0)}
IC_L, IC_S = 28, 24              # icon sizes (pixel-fitted bitmaps, recoloured)
# ================================================================


# semantic icon name -> Lucide glyph name (assets/icons pack, or the lucide-sub.ttf fallback)
# semantic name -> key in assets/icons/icons.json (pack keys are '<key>_<size>')
IC = dict(menu='menu', sun='sun', pause='pause', play='play', stop='stop', tune='tune', home='home',
          spool='filament', folder='files', controls='controls', settings='settings', wifi='wifi', check='check',
          back='back', again='again', power='power', restart='restart', fwd='fwd', info='info', delete='delete',
          load='load', unload='unload', heat='heat', dry='dry', move='move', sort='sort', close='close',
          warn='warn', down='down', stock='stock', motors='motors_off', empty='folder-open', offline='unplug',
          alert='triangle-alert', layers='layers', file='image-off', nozzle='nozzle', bed='bed', clock='clock')
# pack key -> Lucide font glyph (fallback only, when the bitmap pack is missing)
_FONT_NAME = {'stop': 'square', 'tune': 'gauge', 'home': 'house', 'filament': 'disc-3', 'files': 'folder',
              'controls': 'sliders-horizontal', 'back': 'chevron-left', 'again': 'rotate-ccw', 'restart': 'refresh-cw',
              'fwd': 'chevron-right', 'delete': 'trash-2', 'load': 'arrow-down-to-line', 'unload': 'arrow-up-from-line',
              'heat': 'thermometer', 'dry': 'flame', 'sort': 'arrow-down-wide-narrow', 'close': 'x',
              'warn': 'triangle-alert', 'down': 'chevron-down', 'stock': 'monitor', 'motors_off': 'zap-off',
              'nozzle': 'thermometer', 'bed': 'thermometer', 'storage': 'hard-drive'}


# ---------------------------------------------------------------- fonts
_fonts = {}
_fallback_views = {}
WEIGHTS = {'m': 'Medium', 's': 'SemiBold', 'b': 'Bold', 'x': 'ExtraBold'}
CJK = os.environ.get('KOBRA_CJK_FONT', '/ac_lib/lib/qt/fonts/NotoSansHans-Medium.otf')
FILENAME_FACES = {'arabic': 'Filename-Arabic.ttf', 'hebrew': 'Filename-Hebrew.ttf'}
LUCIDE = os.path.join(HERE, 'assets', 'lucide-sub.ttf')


def native_font(size, w):
    k = (size, w)
    if k not in _fonts:
        if PROFILE_STARTUP:
            begin = time.monotonic()
        path = (LUCIDE if w == 'i' else CJK if w == 'cjk' else
                os.path.join(HERE, 'fonts', FILENAME_FACES[w] if w in FILENAME_FACES else
                             'Inter-%s.ttf' % WEIGHTS[w]))
        _fonts[k] = create_font(path, size, w)
        if PROFILE_STARTUP:
            startup_event('font %s %d px loaded (%.1fms)' % (w, size, (time.monotonic() - begin) * 1000))
    return _fonts[k]


def is_fallback(weight):
    return weight in FILENAME_FACES or weight == 'cjk'


def font(size, w='m'):
    if is_fallback(w):
        return fallback_view(size, w)
    return native_font(size, w)


# ---------------------------------------------------------------- icons (pixel-fitted alpha bitmaps)
class Icons:
    """Loads assets/icons/icons.pack once; each icon is an lv_image_dsc_t in RAM, recoloured at draw
    time. Falls back to the Lucide subset font (same glyphs, not pixel-fitted) when the pack is absent."""
    def __init__(self):
        self.ok = False
        self.dsc = {}
        self.keep = []
        try:
            import json
            d = os.path.join(HERE, 'assets', 'icons')
            fmt = os.environ.get('KOBRA_ICON_FMT', 'A8')
            pack, idx = ('icons.pack', 'icons.json') if fmt == 'A8' else ('icons_argb.pack', 'icons_argb.json')
            self.index = json.load(open(os.path.join(d, idx)))
            self.blob = open(os.path.join(d, pack), 'rb').read()
            self.cf = 0x0E if fmt == 'A8' else 0x10
            self.bpp = 1 if fmt == 'A8' else 4
            self.ok = True
        except Exception as e:
            log.info('icon pack unavailable (%s); using the Lucide font', e)

    @cached_property
    def glyphs(self):
        try:
            import json
            with open(os.path.join(HERE, 'assets', 'lucide-sub.json')) as index:
                return json.load(index)
        except (OSError, ValueError):
            return {}

    def get(self, name, size):
        k = '%s_%d' % (name, size)
        if k in self.dsc:
            return self.dsc[k]
        e = self.index.get(k) if self.ok else None
        if e is None:
            return None
        n = e['stride'] * e['h']
        buf = lv.ffi.new('uint8_t[]', self.blob[e['off']:e['off'] + n])
        d = lv.ffi.new('lv_image_dsc_t *')
        d.header.magic = 0x19
        d.header.cf = self.cf
        d.header.w = e['w']
        d.header.h = e['h']
        d.header.stride = e['stride']
        d.data_size = n
        d.data = buf
        self.keep.append(buf)
        self.dsc[k] = d
        return d


ICONS_ = None


def image_dsc_from_bin(path):
    """LVGL 9 .bin (12-byte header + pixels) -> (dsc, keepalive) in RAM; drawn as a plain blit."""
    raw = open(path, 'rb').read()
    hdr = int.from_bytes(raw[0:4], 'little')
    wh = int.from_bytes(raw[4:8], 'little')
    st = int.from_bytes(raw[8:12], 'little')
    buf = lv.ffi.new('uint8_t[]', raw[12:])
    d = lv.ffi.new('lv_image_dsc_t *')
    d.header.magic = hdr & 255
    d.header.cf = (hdr >> 8) & 255
    d.header.w = wh & 0xffff
    d.header.h = wh >> 16
    d.header.stride = st & 0xffff
    d.data_size = len(raw) - 12
    d.data = buf
    return d, buf


def image_from_dsc(p, x, y, d):
    im = lv.image(p)
    im.remove_style_all()
    im.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    lv._lvgl.lv_image_set_src(im._pointer, d)
    im.set_pos(int(x), int(y))
    return im


# LVGL copies the binding's by-value color into the style.
lv_color = lru_cache(maxsize=128)(lv.color_hex) if HOTPATH_TUNING else lv.color_hex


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
    """Filament color as accent, clamped away from reserved status colors."""
    if c is None:
        return SILVER
    h, s, l = hsl(c)
    if l < .3 or l > .85 or s < .25 or h <= 15 or h >= 335 or 25 <= h <= 65 or 90 <= h <= 160:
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
        return 'Silver' if l > .7 else 'Gray' if l > .3 else 'Charcoal'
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


def set_fill(o, color, opacity=255):
    o._base_fill = (color, opacity)
    o.set_style_bg_color(lv_color(color), 0)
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
        o.set_style_border_color(lv_color(border), 0)
        o.set_style_border_width(bw, 0)
        o.set_style_border_opa(255, 0)
    if outline is not None:   # selection ring drawn outside the box: doesn't shift the content
        o.set_style_outline_color(lv_color(outline), 0)
        o.set_style_outline_width(3, 0)
        o.set_style_outline_opa(255, 0)
        o.set_style_outline_pad(0, 0)
    o.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
    # plain boxes must not eat touches: only tap()/hold() make something pressable, so a press
    # anywhere on a button (its icon, its text column) reaches the button itself
    o.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    return o


def scroll_clip(parent, x, y, w, h):
    viewport = box(parent, x, y, w, h)
    viewport.remove_flag(lv.OBJ_FLAG.OVERFLOW_VISIBLE)
    viewport.add_flag(lv.OBJ_FLAG.CLICKABLE)
    return viewport


def lh(t):
    """Line box of a type token (Inter: 1.21 em; caps sit centred in it, so centring the box centres caps)."""
    return int(T[t][0] * 1.21 + .5)


def ty(cy, t):
    """Top y that vertically centres a one-line label of token t on cy."""
    return int(cy - lh(t) / 2 + .5)


def text_font(s, token):
    size, weight, _ = T[token]
    if any(ord(ch) > 0x2E7F for ch in s) and os.path.isfile(CJK):
        weight = 'cjk'
    return font(size, weight)


def measure(s, token, face=None):
    # The binding keeps every lv.point wrapper in its object registry. LVGL
    # only writes to this output buffer during the call, so use an untracked one.
    size = lv.ffi.new('lv_point_t *')
    face = face or text_font(s, token)
    lv._lvgl.lv_text_get_size(size, s.encode('utf-8'), face._pointer if face else lv.ffi.NULL,
                              T[token][2], 0, 32767, lv.TEXT_FLAG.EXPAND.value)
    return size.x


def baseline(y, token):
    face = font(*T[token][:2])._pointer
    return y - face.line_height + face.base_line


def balance_lines(s, width, ink_width):
    """Fit one paragraph by width and rebalance an orphaned second line."""
    rows = []
    rest = s
    while ink_width(rest) > width:
        end = 1
        while end < len(rest) and ink_width(rest[:end + 1]) <= width:
            end += 1
        boundary = rest.rfind(' ', 0, end + 1)
        if boundary > 0:
            end = boundary
        tail = rest[end:].lstrip()
        if ink_width(tail) < .4 * ink_width(rest[:end]):
            cjk = any('\u3400' <= ch <= '\u9fff' for ch in rest)
            breaks = (i for i in range(1, min(end + 1, len(rest))) if rest[i] == ' ' or
                      cjk and '\u3400' <= rest[i - 1] <= '\u9fff' and '\u3400' <= rest[i] <= '\u9fff')
            balance = (lambda value: len(value.replace(' ', ''))) if cjk else ink_width
            end = min((i for i in breaks if ink_width(rest[i:].strip()) <= width), default=end,
                      key=lambda i: abs(balance(rest[:i].rstrip()) - balance(rest[i:].strip())))
        rows.append(rest[:end].rstrip())
        rest = rest[end:].lstrip()
    return rows + [rest]


def middle_ellipsis(s, width, ink_width):
    words = s.split()
    if len(words) > 1:
        options = []
        for suffix in range(1, len(words)):
            tail = '… ' + ' '.join(words[-suffix:])
            if ink_width(tail) > width:
                break
            for prefix in range(len(words) - suffix):
                left = ' '.join(words[:prefix])
                candidate = left + ' ' + tail if left else tail
                if ink_width(candidate) <= width:
                    options.append((bool(prefix), prefix + suffix, suffix, candidate))
        if options:
            return max(options)[-1]
    if not s:
        return s
    for end in range(min(len(s), 12), 3, -1):
        for start in range(min(len(s) - end - 1, 12), 3, -1):
            candidate = s[:start].rstrip() + ' … ' + s[-end:].lstrip()
            if ink_width(candidate) <= width:
                return candidate
        if ink_width('…' + s[-end:]) <= width:
            return '…' + s[-end:]
    return '…'


_filename_faces = {}


def font_view(native, get_glyph):
    view = lv.font.__new__(lv.font)
    view._pointer = lv.ffi.new('lv_font_t *')
    view._pointer[0] = native[0]
    view._pointer.get_glyph_dsc = get_glyph
    return view, get_glyph  # Keep the callback alive while LVGL holds the view.


def fallback_view(size, weight, *, filename=False):
    """Keep metrics and LVGL pointers stable while the native face can be shed."""
    key = size, weight, filename
    if key not in _fallback_views:
        original = native_font(size, weight)
        if original is None:
            return None
        native = original._pointer
        from filename_text import script

        @lv.ffi.callback(lv.ffi.typeof(native.get_glyph_dsc))
        def glyph(view, out, code, next_code):
            if filename:
                if script(chr(code)) != weight:
                    return False
                if next_code and script(chr(next_code)) != weight:
                    next_code = 0
            if view.dsc == lv.ffi.NULL:
                face = native_font(size, weight)
                if face is None:
                    return False
                # Bitmap and release callbacks also read the resolved font's descriptor.
                view.dsc = face._pointer.dsc
            return native_glyph(view, out, code, next_code)

        native_glyph = native.get_glyph_dsc
        _fallback_views[key] = font_view(native, glyph)
    return _fallback_views[key][0]


def shed_fallback_fonts(fonts):
    # Draw tasks are idle here. Clear every borrower before closing its
    # TinyTTF streams and caches. A later glyph lookup reloads just that face.
    for view, _ in _fallback_views.values():
        view._pointer.dsc = lv.ffi.NULL
    for key in tuple(fonts):
        if is_fallback(key[1]):
            face = fonts.pop(key)
            if face:
                lv.tiny_ttf_destroy(face)


def filename_primary(size, weight):
    """Route only plausible glyphs to TinyTTF, including during LVGL layout."""
    key = size, weight
    if key not in _filename_faces:
        from filename_text import script

        original = font(size, weight)
        if original is None:
            return None
        native = original._pointer
        get_glyph = native.get_glyph_dsc

        @lv.ffi.callback(lv.ffi.typeof(get_glyph))
        def glyph(face, out, code, next_code):
            if script(chr(code)) is not None:
                return False
            if next_code and script(chr(next_code)) is not None:
                next_code = 0  # kerning is meaningful within a face only
            return get_glyph(face, out, code, next_code)

        _filename_faces[key] = font_view(native, glyph)
    return _filename_faces[key][0]


def filename_face(value, token):
    from filename_text import script

    size, weight, _ = T[token]
    needed = {script(ch) for ch in value if ord(ch) > 127}
    if not needed.intersection(('arabic', 'hebrew', 'cjk')):
        return font(size, weight)
    # Use Inter's ascent and baseline for mixed text. The vendor CJK face's
    # own baseline offset can place the first glyph row outside a CLIP label.
    primary = filename_primary(size, weight)
    fallback = lv.ffi.NULL
    for name in ('cjk', 'hebrew', 'arabic'):
        face = _fallback_views.get((size, name, True))
        face = face[0] if face else None
        if face is None and name in needed and (name != 'cjk' or os.path.isfile(CJK)):
            face = fallback_view(size, name, filename=True)
        if face:
            face._pointer.fallback = fallback
            fallback = face._pointer
    primary._pointer.fallback = fallback
    return primary


def plain_name_rows(value, width, lines, ink):
    rows = balance_lines(value, width, ink)
    if lines is not None and len(rows) > lines:
        rest = value
        for row in rows[:lines - 1]:
            rest = rest[len(row):].lstrip()
        return rows[:lines - 1] + [middle_ellipsis(rest, width, ink)], True
    return rows, False


def filename_rtl(s):
    if s.isascii():
        return False
    from filename_text import is_rtl
    return is_rtl(s)


def name_layout(s, token, width, lines=None, *, identify=False):
    """Return fitted visual lines, their font and whether content was elided."""
    if s.isascii() and (s.isprintable() or not s) and not identify:
        face = font(*T[token][:2])
        rows, elided = plain_name_rows(s, width, lines, lambda value: measure(value, token, face))
        return rows, face, elided

    from filename_text import JOINERS, fit, identifier, prepare, script

    face = filename_face(s, token)
    dsc = lv.ffi.new('lv_font_glyph_dsc_t *')
    ink = lambda value: measure(value, token, face)

    def has_glyph(ch):
        return ord(ch) < 128 or (lv._lvgl.lv_font_get_glyph_dsc(face._pointer, dsc, ord(ch), 0)
                                and not dsc.is_placeholder)

    rtl = filename_rtl(s)
    parts, replaced = prepare(s, has_glyph, rtl=rtl)
    if not replaced and not identify and not any(ch in JOINERS or script(ch) for ch in s):
        rows, elided = plain_name_rows(s, width, lines, ink)
    else:
        identity = '[#' + identifier(s) + ']' if identify or replaced else ''
        rows, elided = fit(parts, ink, width, lines, identity, rtl=rtl)
    if all(row.isascii() for row in rows):
        face = font(*T[token][:2])
    return rows, face, elided


def name_text(p, s, x, y, token, width, lines, color=TX, *, layout=None):
    """Draw the same visual lines and font that were used to fit the name."""
    rows, face, _ = layout or name_layout(s, token, width, lines)
    l = token_text(p, '\n'.join(rows), x, y, token, color, width=width, lines=len(rows), face=face,
                   align='right' if filename_rtl(s) else None)
    l.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
    if face == _filename_faces.get(T[token][:2], (None,))[0]:
        l.set_height(lh(token) * len(rows) + 2)
    l.update_layout()
    return l


def token_text(p, s, x, y, t='caption', color=TX, width=None, align=None, lines=1, ls=None, face=None):
    track = T[t][2]
    l = lv.label(p)
    s = str(s)
    inter = font(*T[t][:2])
    face = face or text_font(s, t)
    l.set_style_text_font(face, 0)
    l.set_text(s)
    if face != inter:
        native = face._pointer
        l.set_style_text_line_space(lh(t) - native.line_height, 0)
        y += native.base_line - native.line_height + inter._pointer.line_height - inter._pointer.base_line
    l.set_style_text_color(lv.color_hex(color), 0)
    if ls is not None or track:
        l.set_style_text_letter_space(ls if ls is not None else track, 0)
    if width:
        l.set_width(int(width))
        l.set_height(lh(t) * (lines - 1) + max(lh(t), face._pointer.line_height))
        l.set_long_mode(lv.LABEL_LONG_MODE.DOTS)   # DOTS needs a fixed height; wraps up to `lines`
        if align == 'right':
            l.set_style_text_align(lv.TEXT_ALIGN.RIGHT, 0)
        elif align == 'center':
            l.set_style_text_align(lv.TEXT_ALIGN.CENTER, 0)
    l.set_pos(int(x), int(y))
    return l


def fit_lines(s, width, ink_width, max_lines):
    rows = [row for para in s.split('\n') for row in balance_lines(para, width, ink_width)]
    if len(rows) > max_lines:
        rows = rows[:max_lines]
        last = rows[-1]
        while last and ink_width(last + '…') > width:
            word_break = last.rfind(' ')
            last = last[:word_break] if word_break > 0 else last[:-1]
        rows[-1] = last.rstrip('.,;: ') + '…'
    return rows


def status_lines(s):
    return re.sub(r'(?<=[.!?]) +(?=[A-Z])', '\n', s)


def wrap(p, s, x, y, t, color, width, max_lines):
    """Fit and clip explicit lines with the same metrics used to draw them."""
    face = text_font(s, t)
    rows = fit_lines(s, width, lambda value: measure(value, t, face), max_lines)
    l = token_text(p, '\n'.join(rows), x, y, t, color, width=width, lines=len(rows), face=face)
    l.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
    l.update_layout()
    return l


def hero_readout(parent, color):
    """Update a fixed group of baseline-aligned digits and smaller units."""
    chunks = [text(parent, '', 0, baseline(205, token), token, color)
              for token in ('hero', 'display', 'hero', 'display')]
    word = text(parent, '', FX, baseline(205, 'display'), 'display', color)
    previous = None

    def update(value):
        nonlocal previous
        if previous == value:
            return
        previous = value
        parts = re.findall(r'[0-9]+°?|[hm%]', value) if re.fullmatch(r'[\d hm°%]+', value) else []
        word.set_text('' if parts else value)
        x = FX - 2
        for i, label in enumerate(chunks):
            part = parts[i] if i < len(parts) else ''
            label.set_text(part)
            label.set_x(x)
            if part:
                x += measure(part, 'hero' if i % 2 == 0 else 'display') + (4 if i % 2 == 0 else 14)

    def set_color(color):
        for label in (*chunks, word):
            label.set_style_text_color(lv.color_hex(color), 0)

    return update, set_color


def text(p, s, x, y, size='caption', weight=None, color=TX, width=None, align=None, ls=None, lines=1, face=None):
    if isinstance(size, str):
        token = size
        if weight is not None:
            color = weight
    else:
        token = min(T, key=lambda key: abs(T[key][0] - size) + 4 * (T[key][1] != (weight or 'm')))
    return token_text(p, s, x, y, token, color, width, align, lines, ls, face)


def icon(p, name, x, y, size=IC_S, color=TX):
    """Pixel-fitted bitmap icon (size x size square, glyph optically centred), recoloured."""
    key = IC.get(name, name)
    d = ICONS_.get(key, size) if ICONS_ else None
    if d is not None:
        im = image_from_dsc(p, x, y, d)
        im.set_size(size, size)
        im.set_style_image_recolor(lv.color_hex(color), 0)
        im.set_style_image_recolor_opa(255, 0)
        return im
    o = box(p, x, y, size, size)
    code = (ICONS_.glyphs if ICONS_ else {}).get(_FONT_NAME.get(key, key))
    if code:
        l = lv.label(o)
        l.set_text(chr(code))
        l.set_style_text_font(font(size, 'i'), 0)
        l.set_style_text_color(lv.color_hex(color), 0)
        l.center()
    return o


def preview_placeholder(parent, width, art_height):
    height = IC_S + G + lh('caption')
    group = box(parent, 0, (art_height - height) // 2, width, height)
    icon(group, 'image-off', (width - IC_S) // 2, 0, IC_S, TX3)
    text(group, 'No preview', 0, IC_S + G, 'caption', TX2, width=width, align='center')
    return group


def recolor(o, c):
    """Change an icon's colour (bitmap: image_recolor; font fallback: its label)."""
    o.set_style_image_recolor(lv.color_hex(c), 0)
    if o.get_child_count():
        o.get_child(0).set_style_text_color(lv.color_hex(c), 0)


DIGITS = '0123456789'
# Default stock caches hold thousands of glyphs per face. Large readouts
# only need their digits and units, while small text also sees file names.
CACHE_GLYPHS = {
    (120, 'x'): 20, (56, 'x'): 48, (32, 'x'): 48, (24, 'b'): 96,
    (20, 's'): 128, (20, 'm'): 128, (18, 's'): 96, (18, 'm'): 96,
}
WARM_TEXT = {
    (120, 'x'): DIGITS + '°',
    (56, 'x'): DIGITS + '°hm→Starting',
    (32, 'x'): DIGITS + '°−+OffPrinter Offline',
    (24, 'b'): 'Home Files Controls Settings Filament Print Start Ready',
    (20, 's'): DIGITS + '°%−+Light Menu Back Print Pause Resume Stop Tune Off',
    (20, 'm'): DIGITS + ': APM°%/·−+<→…Layer Heating Ready Cooling Holding time left done Retry',
    (18, 's'): 'Home Files Filament Controls Settings PRINTING HEATING STARTING PAUSED OFFLINE…',
    (18, 'm'): DIGITS + '°%·−+<→…Heating nozzle bed Cooling Holding Speed left Loading filament',
}


def create_font(path, size, weight):
    limit = 64 if is_fallback(weight) else CACHE_GLYPHS.get((size, weight))
    if limit is None:
        return lv.tiny_ttf_create_file(path, size)
    return lv.tiny_ttf_create_file_ex(path, size, lv.FONT_KERNING.NORMAL, limit)


def warm_glyph(face, descriptor, char):
    lib = lv._lvgl
    if lib.lv_font_get_glyph_dsc(face._pointer, descriptor, ord(char), 0) and descriptor.box_w > 1:
        lib.lv_font_get_glyph_bitmap(descriptor, lv.ffi.NULL)
        lib.lv_font_glyph_release_draw_data(descriptor)


class GlyphWarmup:
    """Warm up to four glyphs per idle wake, checking a 1 ms budget between glyphs."""

    def __init__(self, fonts, get_font):
        self.fonts = fonts
        self.get_font = get_font
        self.jobs = self._jobs()
        self.next_at = 0.0
        self.shed_for_pressure = False

    @staticmethod
    def _jobs():
        return ((key, char) for key, text in WARM_TEXT.items() for char in dict.fromkeys(text))

    def recover(self):
        if not self.shed_for_pressure:
            return False
        self.shed_for_pressure = False
        self.jobs = self._jobs()
        self.next_at = 0.0
        return True

    def step(self):
        if self.jobs is None:
            return
        end = perf_counter() + .001
        dsc = lv.ffi.new('lv_font_glyph_dsc_t *')
        for _ in range(4):
            if perf_counter() >= end:
                break
            job = next(self.jobs, None)
            if job is None:
                self.jobs = None
                break
            key, char = job
            warm_glyph(self.get_font(*key), dsc, char)
        self.next_at = monotonic() + .040

    def shed(self):
        if self.shed_for_pressure:
            return False
        self.shed_for_pressure = True
        self.jobs = None
        shed_fallback_fonts(self.fonts)
        for key, face in self.fonts.items():
            if face and key in CACHE_GLYPHS:
                # tiny_ttf resets both LRUs without changing the label's font pointer or metrics.
                lv.tiny_ttf_set_size(face, key[0])
        return True
