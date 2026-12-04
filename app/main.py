"""Kobra S1 screen app (v2) - Python + LVGL 9 via Rinkhals' binding.

Implements the round-7 design (mockups/ui-v7.html) on top of Rinkhals' Moonraker, which drives the
stock firmware. Layout is absolute for the fixed 800x480 panel. All I/O lives in moon.py threads;
this file only builds screens and reacts to state.
"""
import os
import time

PROFILE_STARTUP = os.environ.get('KOBRA_PROFILE_STARTUP') == '1'
if PROFILE_STARTUP:
    _startup_profile = [('main entered', time.monotonic())]

from functools import lru_cache
import gc
import logging
import logging.handlers
import math
import re
from select import select as select_fds
import shutil
import signal
import sys
import traceback

sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ui_priority import Foreground, UiPriority, activity_mode
from printmode import PrintMode
from print_eta import (PrintETA, finish_caption, heat_percent, home_print_phase, home_progress,
                       print_finishing, print_percent)
tuned_path = os.path.join(HERE, 'artifacts', 'tuned')
tuned_package = os.path.join(tuned_path, 'lvgl')
use_tuned = (os.environ.get('KOBRA_LVGL_STOCK') != '1' and
             os.path.isfile(os.path.join(tuned_package, '__init__.py')) and
             os.path.isfile(os.path.join(tuned_package, 'lvgl-arm-linux-uclibc.so')))
if use_tuned:
    sys.path.insert(0, tuned_path)
_before_lvgl = Foreground.snapshot()
try:
    import lvgl as lv  # noqa: E402
except (ImportError, OSError) as exc:
    if not use_tuned:
        raise
    sys.path.remove(tuned_path)
    tuned_error = exc
    use_tuned = False
    import lvgl as lv  # noqa: E402
else:
    tuned_error = None
from moon import Moon, filament_allowed, file_revision, gate_has_spool, loaded_gate, parse_hex, paused_runout  # noqa: E402
from filament_color import colors_match
from material_names import file_material, material_name, slot_material_labels
from settings_ui import mount_wifi, refresh_versions
from boot_handoff import BOOT_VIEW, BootFrame, BootOwnershipError, BootReveal, waiting_for_printer  # noqa: E402
from boot_handoff import native_image, wait_hero, wait_status
from hero_layout import HOME_HERO_RECT
from waiting_art import STATUS_X, STATUS_W
from heap_trim import HeapTrim  # noqa: E402
from fbdev_180 import DisplayPipeline
from kms_display import MEMORY_RECOVER_KIB, MEMORY_SHED_KIB, SNAPSHOT_LIMIT, available_kib
from memory_budget import (GROW_KIB, GROW_MARGIN_KIB, LEAN_SHED, REARM_KIB, TINT_CANCEL_KIB, TINT_RESERVE_KIB,
                           MemoryBudget, register_asset_caches, register_rail_cache)
from kms_restore import backlight_can_ramp, set_backlight
from queued_pointer import QueuedPointer  # noqa: E402
from stock_ui import mark_home_ready
from thumb_cache import FILES_PAGE_SIZE, VISIBLE_WORK_KIB, ThumbnailCache, files_cache_name, files_image_source, thumbnail_paths, thumbnail_source
from ui_events import (FILES_SOURCES_CHANGED, GROWTH_INVALIDATED, GROWTH_READY, LIVE_STATUS, MEMORY_CHANGED,
                       STOCK_PAUSED, WakePipe)
from files_thumb_layout import (BAND as FILES_THUMB_BAND, HEIGHT as FILES_THUMB_H,
                                WELL as FILES_WELL, WIDTH as FILES_THUMB_W)
from ui_motion import (Motion, EasedValue, LinearFill, ScrollSurface, SurfaceMotion,
                       FRAME_MS, PANEL_PERIOD_S, PRESS_OUT, HOLD_SECONDS,
                       HOLD_HEIGHT_PX, HOLD_INSET_PX, HOLD_BOTTOM_PX,
                       PROGRESS_STEP_PX, BANNER_SECONDS, SETTLE, FLICK,
                       BrightnessRamp, BACKLIGHT_DIM_S, BACKLIGHT_WAKE_S, WAKE_FRAME_TIMEOUT_S)
import print_tune
from print_tune import SPEED_PRESETS
import ui_type
from ui_type import (ACT_H, ACT_Y, BAD, BAD_S, BG, BODY_Y, CIRCLE, CW, DARK_BODY, DARK_RIM, DIM, FW, FX, G, H,
                     HAIR, HEAT, HOTPATH_TUNING, IC, IC_L, IC_S, LIGHT, M, OK, ONPRI, ONPRI2, PAD, PRI, PRI_P,
                     QR_LIGHT, R_CARD, R_CTL, R_DLG, R_IN, RAIL_W, S, S2, S3, SEL_W, SILVER, T, TOP_H, TOP_Y,
                     TX, TX2, TX3, TX_DISABLED_SUB, TXOFF, W, WARN, WELL, X0,
                     GlyphWarmup, _fonts, accent, baseline, box, color_dist, color_name, fit_lines,
                     font, hero_readout, hsl, icon, image_dsc_from_bin, image_from_dsc, lh, lv_color, measure,
                     mix, name_text, preview_placeholder, recolor, rgb, ring_of, scroll_clip,
                     set_fill, startup_event,
                     status_lines, text, ty, wrap)
from controls_layout import controls_tabs, move_status
from touch_gesture import Contact
from start_layout import CHOICE_PITCH, CHOICE_Y, PREVIEW_H, draw_pending_choices, draw_slot_colors, filename_scroll, start_title
from file_title import directory_context, refresh_file_title
from files_motion import clear_grid_image, fill_preview, finish_preview, make_grid, move_grids, warm_preview
if PROFILE_STARTUP:
    _startup_profile.append(('imports loaded', time.monotonic()))

time.tzset()   # TZ comes from kobra-ui.sh
logging.basicConfig(handlers=[logging.handlers.RotatingFileHandler('/tmp/kobra-ui.log', maxBytes=256 * 1024,
                                                                    backupCount=1)],
                    level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s', force=True)
log = logging.getLogger('ui')
APP_LOG = '/tmp/kobra-ui.log'
if use_tuned:
    log.info('LVGL library %s', lv._library_path)
elif tuned_error is not None:
    log.warning('Using stock LVGL after tuned library load failed: %s', tuned_error)

ICONS = '/useremain/rinkhals/.current/opt/rinkhals/ui/assets/MaterialIcons-Regular.ttf'
DEBUG = os.environ.get('KOBRA_DEBUG')
PROFILE_WAKE = os.environ.get('KOBRA_PROFILE_WAKE') == '1'
DEMO = os.environ.get('KOBRA_DEMO')  # "printing" | "paused" to preview a state without printing


SCRIM_OPA = 204
SLICER_HINT = 'Slice in OrcaSlicer or Anycubic Slicer Next.\nSend the file to the printer.'
DIM_AFTER, DIM_LEVEL = int(os.environ.get('KOBRA_DIM_AFTER', '180')), 70
ACTIVE = ('printing', 'paused')
BED_REMOVAL_TEMP = 35
OFFLINE_GRACE_S = 3.0
_thumb_cache = None
_stop_requested = False

VIEWS = {name: (name, name) for name in ('offline', 'print', 'done', 'error')}
BROWSE_VIEWS = {name: ('browse', name) for name in ('home', 'files', 'start', 'filament', 'controls', 'settings')}
BROWSE_TABS = tuple(BROWSE_VIEWS[name] for name in ('home', 'filament', 'files', 'controls', 'settings'))
COMMAND_PARTS = (BROWSE_VIEWS['controls'], BROWSE_VIEWS['files'], BROWSE_VIEWS['start'], VIEWS['error'])
PENDING_LABELS = {'pause': 'Pausing…', 'resume': 'Resuming…', 'cancel': 'Stopping…'}
EMPTY = {}  # read-only fallback for missing status objects
GC_YOUNG_THRESHOLD = 1800
GC_IDLE_THRESHOLD = 700
GC_STARTUP_IDLE_S = 3
IDLE_TOUCH_GAP = 2
IDLE_FRAME_GAP = .6
IDLE_WORK_GAP = .4

# ---------------------------------------------------------------- small helpers
def num(x, d=0.0):
    try:
        v = float(x)
        return v if v == v else d
    except Exception:
        return d


def mat_key(m):
    return (m or '').upper().replace('+', '').strip()


def mat_ok(want, have):
    w, h = mat_key(want), mat_key(have)
    return not w or w == '?' or w == h or w.startswith(h) or h.startswith(w)


def slot_match(want, color, gate):
    if not gate or not gate['ok']:
        return 'empty'
    if not mat_ok(want, gate['mat']):
        return 'mismatch'
    if mat_key(want) in ('', '?') or mat_key(gate['mat']) in ('', '?'):
        return 'unknown_material'
    if color is None or gate.get('color_missing'):
        return 'unknown_color'
    return 'match' if colors_match(color, gate['c']) else 'different_color'


def clock(t=None):
    lt = time.localtime(t or time.time())
    return '%d:%02d %s' % (lt.tm_hour % 12 or 12, lt.tm_min, 'AM' if lt.tm_hour < 12 else 'PM')


def duration_minutes(sec):
    return max(0, int(num(sec))) // 60


def format_minutes(minutes):
    h, m = divmod(minutes, 60)
    return '%dh %02dm' % (h, m) if h else '%dm' % m


if HOTPATH_TUNING:
    format_minutes = lru_cache(maxsize=128)(format_minutes)


def dur(sec):
    sec = max(0, int(num(sec)))
    if HOTPATH_TUNING:
        return format_minutes(sec // 60)
    h, m = sec // 3600, (sec % 3600) // 60
    return '%dh %02dm' % (h, m) if h else '%dm' % m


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


if HOTPATH_TUNING:
    short_name = lru_cache(maxsize=128)(short_name)


# ---------------------------------------------------------------- widget primitives
GUARD = [lambda for_press=False: False]  # App suppresses wake and canceled presses.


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
    return o.add_event_cb(fn, code, None)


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


MOTION = None
TAPS = {}
PRESS_COLORS = {}
PRESSED_FILLS = {}
PRESS_RELEASES = {}
CONTACT_PRESS = None


def _tap_down(e):
    global CONTACT_PRESS
    if not GUARD[0](True):
        o = e.get_current_target_obj()
        _, accept = TAPS.get(o._pointer, (None, None))
        if accept is None or accept():
            CONTACT_PRESS = o
            show_press(o)


def set_spool_press(o, pressed):
    for image, rest, down in getattr(o, '_pressed_spools', {}).values():
        lv._lvgl.lv_image_set_src(image._pointer, (down if pressed else rest)[0])


def show_press(o):
    key = o._pointer
    pressed = PRESS_COLORS[key]
    MOTION.stop(o)
    PRESS_RELEASES.pop(key, None)
    state = lv.STATE.USER_1
    _, opa = getattr(o, '_base_fill', (0, 0))
    opa = o._press_opa or opa or 255
    PRESSED_FILLS[key] = opa
    o.set_style_bg_color(lv_color(pressed), state)
    o.set_style_bg_opa(opa, state)
    o.add_state(state)
    set_spool_press(o, True)
    MOTION.request_press_frame()


def _tap_up(e):
    o = e.get_current_target_obj()
    o._tap_released = CONTACT_PRESS is o and e.get_code() == lv.EVENT_CODE.RELEASED.value
    release_press(o)


def release_press(o):
    global CONTACT_PRESS
    if CONTACT_PRESS is o:
        CONTACT_PRESS = None
    key = o._pointer
    pressed_opa = PRESSED_FILLS.pop(key, None)
    if pressed_opa is None:
        return
    pressed = PRESS_COLORS[key]
    state = lv.STATE.USER_1
    last_color, last_opa = pressed, pressed_opa

    def draw(t):
        nonlocal last_color, last_opa
        rest, opa = getattr(o, '_base_fill', (0, 0))
        t = min(1, t)
        color = mix(pressed, rest, t) if opa else pressed
        opacity = round(pressed_opa + (opa - pressed_opa) * t)
        if color != last_color:
            o.set_style_bg_color(lv_color(color), state)
        if opacity != last_opa:
            o.set_style_bg_opa(opacity, state)
        changed = (color, opacity) != (last_color, last_opa)
        last_color, last_opa = color, opacity
        return changed

    def done():
        PRESS_RELEASES.pop(key, None)
        o.remove_state(state)
        set_spool_press(o, False)

    PRESS_RELEASES[key] = o
    MOTION.start(o, draw, PRESS_OUT, done=done)


def cancel_contact_press():
    o = CONTACT_PRESS
    if o is not None:
        release_press(o)
        cancel_hold = getattr(o, '_cancel_hold', None)
        if cancel_hold is not None:
            cancel_hold(None)


def settle_presses():
    # Commit resting fills with the modal's first paint. Later frames can leave its backdrop alone.
    for o in PRESS_RELEASES.values():
        MOTION.stop(o)
        o.remove_state(lv.STATE.USER_1)
        set_spool_press(o, False)
    PRESS_RELEASES.clear()


def _tap_click(e):
    o = e.get_current_target_obj()
    if not getattr(o, '_tap_released', False):
        return
    o._tap_released = False
    cb, accept = TAPS[o._pointer]
    if not GUARD[0](True) and (accept is None or accept()):
        cb()


def _tap_delete(e):
    global CONTACT_PRESS
    o = e.get_current_target_obj()
    if CONTACT_PRESS is o:
        CONTACT_PRESS = None
    key = o._pointer
    TAPS.pop(key, None)
    PRESS_COLORS.pop(key, None)
    PRESSED_FILLS.pop(key, None)
    PRESS_RELEASES.pop(key, None)


def press_feedback(o, pressed, opacity=None):
    if o._pointer in PRESS_COLORS:
        return
    PRESS_COLORS[o._pointer] = pressed
    o._press_opa = opacity
    widget_event(o, _tap_down, lv.EVENT_CODE.PRESSED)
    for event in (lv.EVENT_CODE.RELEASED, lv.EVENT_CODE.PRESS_LOST, lv.EVENT_CODE.INDEV_RESET):
        widget_event(o, _tap_up, event)
    widget_event(o, _tap_delete, lv.EVENT_CODE.DELETE)


ERROR_COPY = (
    (r'must home axis first', 'Home the printer first', 'Open Controls, then tap Home all before moving the axes.'),
    (r'heater[_ ]bed.*not heating at expected rate', 'The bed didn’t heat up as expected', 'Check the bed heater connection.'),
    (r'not heating at expected rate', 'The nozzle didn’t heat up as expected', 'Check the heater cable and the nozzle sock.'),
    (r'timer too close', 'The printer’s controller stopped', 'The printer was too busy. Restart the firmware to continue.'),
    (r'move out of range', 'The move is outside the print area', 'Check the model position and printer settings in your slicer.'),
    (r'extrude below minimum temp|extruder.*too cold', 'The nozzle is too cold', 'Let the nozzle reach temperature before feeding filament.'),
    (r'no trigger on .* after full movement|endstop .*still triggered|homing failed', 'Homing didn’t finish',
     'Clear anything blocking the printer’s travel, then try Home all again.'),
    (r'extrude only move too long', 'The filament move was too long', 'Check the filament feed path before trying again.'),
    (r'adc out of range', 'A temperature sensor stopped responding', 'Check the heater and temperature sensor connections.'),
    (r'lost communication with mcu', 'The printer lost its controller connection', 'Check the controller connection and restart the firmware.'),
    (r'filament didn.t reach the toolhead', 'Filament didn’t reach the toolhead', 'Check that the spool turns freely and the filament feeds into the ACE.'),
    (r'slot \d+ is still in the toolhead', 'Filament is still in the toolhead', 'Check the spool and filament path before trying Unload again.'),
    (r'ace didn.t take the slot choice', 'The ACE couldn’t set the slots', 'Open the file again and check the selected slots before starting.'),
    (r'ace didn.t (?:start|stop) drying', 'The dryer didn’t respond', 'Check the current dryer status on the Filament screen.'),
    (r'printer is busy|another job is being prepared', 'The printer is busy', 'Wait for the current job to appear, then check its status before starting another.'),
    (r'device\s+chamber_light\s+not found', 'The chamber light is unavailable', 'Check the chamber light settings in the printer service.'),
    (r'filament controls are locked', 'Filament controls are locked', 'Wait for the print to finish or pause for a filament runout.'),
    (r'(?:\bace\b.*(?:timed?\s*out|timeout)|(?:timed?\s*out|timeout).*\bace\b)',
     'The ACE didn’t respond in time', 'Check the ACE connection and try again.'),
    (r'no answer from the printer|connection refused|timed out|timeout', 'The printer service didn’t respond',
     'Wait a moment for the connection to recover, then check the printer’s status.'),
)


def error_copy(raw, default_title, default_body, *, jog=False):
    if jog and 'move out of range' in raw.lower():
        return ('That move would go past the printer’s limits', 'Home the printer or try a smaller step.')
    for pattern, title, body in ERROR_COPY:
        if re.search(pattern, raw, re.I | re.S):
            return title, body
    return default_title, default_body


def tap(o, cb, pressed=S2, ext=0, accept=None, *, press_opa=None):
    o.add_flag(lv.OBJ_FLAG.CLICKABLE)
    o.remove_flag(lv.OBJ_FLAG.PRESS_LOCK)
    if ext:
        o.set_ext_click_area(ext)
    TAPS[o._pointer] = (safe(cb), accept)
    press_feedback(o, pressed, press_opa)
    widget_event(o, _tap_click, lv.EVENT_CODE.CLICKED)
    return o


def outline_flash(o):
    """Return a two-cycle prompt that is cancelled when its button is removed."""
    timer = None
    o.set_style_outline_color(lv.color_hex(TX), 0)
    o.set_style_outline_width(SEL_W, 0)
    o.set_style_outline_opa(0, 0)

    def cancel(event=None):
        nonlocal timer
        if timer is not None:
            timer.delete()
            timer = None

    def start():
        nonlocal timer
        cancel()
        o.set_style_outline_opa(255, 0)
        MOTION.request_frame()
        step = 0

        def advance(t):
            nonlocal step
            step += 1
            o.set_style_outline_opa(255 if step == 2 else 0, 0)
            MOTION.request_frame()
            if step == 3:
                cancel()

        timer = lv.timer_create(advance, 140, None)

    widget_event(o, cancel, lv.EVENT_CODE.DELETE)
    return start


def hold(o, cb, w, h, secs=HOLD_SECONDS, color=BAD, pad_left=0, hint=None):
    """Press-and-hold: lifting early or sliding off cancels immediately."""
    o.add_flag(lv.OBJ_FLAG.CLICKABLE)
    o.remove_flag(lv.OBJ_FLAG.PRESS_LOCK)
    press_feedback(o, S2)
    width = w - 2 * HOLD_INSET_PX
    underline = lv.bar(o)
    underline.remove_style_all()
    underline.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT | lv.OBJ_FLAG.HIDDEN)
    underline.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
    underline.set_pos(HOLD_INSET_PX - pad_left, h - HOLD_BOTTOM_PX)
    underline.set_size(width, HOLD_HEIGHT_PX)
    underline.set_range(0, width)
    indicator = 0x020000  # LV_PART_INDICATOR is shadowed in the generated PART enum.
    underline.set_style_bg_color(lv_color(color), indicator)
    underline.set_style_bg_opa(255, indicator)
    underline.set_style_radius(HOLD_HEIGHT_PX // 2, indicator)
    armed = False
    displayed = 0
    action = safe(cb)

    def draw(t):
        nonlocal displayed
        width_px = max(HOLD_HEIGHT_PX, round(width * t))
        if width_px == displayed:
            return False
        displayed = width_px
        # A native value update invalidates the fixed four-pixel strip without layout.
        # In this LVGL revision the horizontal indicator includes its endpoint.
        underline.set_value(width_px - 1, 0)
        return True

    def up(_):
        nonlocal armed, displayed
        if not armed:
            return
        armed = False
        displayed = 0
        MOTION.stop(underline)
        underline.add_flag(lv.OBJ_FLAG.HIDDEN)
        MOTION.request_frame()

    def complete():
        if not armed:
            return
        up(None)
        if not GUARD[0](True):
            action()

    def down(_):
        nonlocal armed
        if not GUARD[0](True):
            armed = True
            underline.remove_flag(lv.OBJ_FLAG.HIDDEN)
            MOTION.start(underline, draw, (secs, None), done=complete, after_paint=True)

    def released(e):
        if armed and hint is not None and not GUARD[0](True):
            hint()
        up(e)

    def disarm(_):
        nonlocal armed
        armed = False

    widget_event(o, down, lv.EVENT_CODE.PRESSED)
    o._cancel_hold = up
    widget_event(o, released, lv.EVENT_CODE.RELEASED)
    for event in (lv.EVENT_CODE.PRESS_LOST, lv.EVENT_CODE.INDEV_RESET):
        widget_event(o, up, event)
    widget_event(o, disarm, lv.EVENT_CODE.DELETE)
    return o


# button kinds -> (fill, label/icon, sub-label, pressed fill)        SPEC §3.2
KIND = {'pri': (PRI, ONPRI, ONPRI2, PRI_P),     # the one primary action
        'n': (S, TX, TX2, S2),                  # secondary
        's2': (S2, TX, TX2, S3),                # secondary inside a dialog
        'dng': (S, BAD, TX2, ui_type.BAD_P),    # destructive (hold)
        'busy': (S, TX, TX2, None),             # command or read in progress
        'tr': (None, TX2, TX3, S2),
        'dim': (DIM, TXOFF, TX_DISABLED_SUB, None)}  # disabled: keep the reason readable


def button(p, x, y, w, h, label, kind='n', ic=None, sub=None, cb=None, on_hold=None, t='body_s',
           selected=False, short_sub=None, size=None, outline=None, sub_color=None, compact=False,
           hold_tip='Hold to confirm', hold_color=None):
    bg, fg, fg2, pressed = KIND[kind]
    icon_size = IC_S if compact or h < 64 else IC_L
    if short_sub and sub:
        icon_width = icon_size + 12 if ic is not None and kind != 'busy' else 0
        if measure(sub, 'caption') > w - 24 - icon_width:
            sub = short_sub
    o = box(p, x, y, w, h, bg=bg, r=R_CARD if h >= 64 else R_CTL, outline=TX if selected else outline)
    o.set_flex_flow(lv.FLEX_FLOW.ROW)
    o.set_flex_align(lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)
    o.set_style_pad_column(12, 0)
    o.set_style_pad_hor(12, 0)
    if ic is not None and kind != 'busy':
        if isinstance(ic, str):
            icon(o, ic, 0, 0, icon_size, fg)
        else:
            ic(o, 0, 0)
    col = box(o, 0, 0, 10, 10)
    col.set_size(lv.SIZE_CONTENT, lv.SIZE_CONTENT)
    col.set_flex_flow(lv.FLEX_FLOW.COLUMN)
    col.set_style_pad_row(0, 0)
    iconless = ic is None or kind == 'busy'
    if iconless:
        col.set_flex_align(lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)
    if label:
        size, wt, track = T['label' if size == 18 else t]
        lt = o.title = lv.label(col)
        lt.set_text(label)
        lt.set_style_text_font(font(size, wt), 0)
        if track:
            lt.set_style_text_letter_space(track, 0)
        title_color = TX3 if kind == 'dim' and sub and sub_color is None else fg
        lt.set_style_text_color(lv.color_hex(title_color), 0)
    if sub:
        t2 = o.subtitle = lv.label(col)
        t2.set_text(sub)
        t2.set_style_text_font(font(*T['caption'][:2]), 0)
        t2.set_style_text_color(lv.color_hex(fg2 if sub_color is None else sub_color), 0)
    if kind == 'busy':
        o.busy_fill, o.busy_progress = bar(o, 4, h - 10, w - 32, 4, TX3, marker=False)
        o.busy_progress(0)
        return o
    if kind == 'dim' and on_hold is None:
        return o
    if DEBUG and (cb or on_hold):
        def _dbg(e, label=label):
            c = e.get_code()
            if c in (1, 3, 8, 10, 11):
                log.info('dbg btn %r code=%s', label, c)
        widget_event(o, _dbg, lv.EVENT_CODE.ALL)
    if cb and kind != 'dim':
        tap(o, cb, pressed)
    hold_hint = None
    if on_hold and sub and hold_tip:
        glyph = o.get_child(0) if ic is not None else None
        hide_glyph = glyph is not None and measure(hold_tip, 'caption') > w - 36 - icon_size

        def restore_subtitle():
            o.subtitle.set_text(sub)
            if hide_glyph:
                glyph.remove_flag(lv.OBJ_FLAG.HIDDEN)
                col.set_flex_align(lv.FLEX_ALIGN.START, lv.FLEX_ALIGN.START, lv.FLEX_ALIGN.START)

        def hold_hint():
            o.subtitle.set_text(hold_tip)
            if hide_glyph:
                glyph.add_flag(lv.OBJ_FLAG.HIDDEN)
                col.set_flex_align(lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER, lv.FLEX_ALIGN.CENTER)
            MOTION.start(o.subtitle, lambda _: False, (3, None), done=restore_subtitle)

    if on_hold:
        if kind == 'dng':
            press_feedback(o, pressed)  # Register the fill before hold's fallback.
        if hold_color is None:
            hold_color = BAD if kind == 'dng' else TX
        hold(o, on_hold, w, h, color=hold_color, pad_left=12, hint=hold_hint)
    return o


SPOOL_SIZES = (28, 32, 40, 48, 56, 88)
SPOOL_PLANES = 10


@lru_cache(maxsize=1)
def spool_masks():
    from pathlib import Path

    data = Path(HERE, 'assets/icons/spools.pack').read_bytes()
    if len(data) != SPOOL_PLANES * sum(size * size for size in SPOOL_SIZES):
        raise OSError('incompatible spool mask pack')
    return data



@lru_cache(maxsize=48)
def colored_spool(size, color, surface):
    """Precompose the shaded filament, fixed hub and edge into one opaque bitmap."""
    start = sum(s * s * SPOOL_PLANES for s in SPOOL_SIZES if s < size)
    n = size * size
    blob = spool_masks()
    shade, lift, coverage, _, dark_rim, highlight = (
        blob[start + i * n:start + (i + 1) * n] for i in range(6))
    details = blob[start + 6 * n:start + SPOOL_PLANES * n]
    dark = hsl(color)[2] < .3
    base = rgb(color)[::-1]
    if dark:
        base = tuple(max(c, floor) for c, floor in zip(base, rgb(DARK_BODY)[::-1]))
    flange = rgb(DARK_RIM)[::-1]
    shine = rgb(SILVER)[::-1]
    background = rgb(surface)[::-1]
    blank = bytes((*background, 255))
    pixels = bytearray()
    for i, (value, alpha) in enumerate(zip(shade, coverage)):
        if not alpha:
            pixels.extend(blank)
            continue
        r, g, b, a = details[4 * i:4 * i + 4]
        if dark:
            rim_alpha = min(dark_rim[i], alpha)
            gloss = min(highlight[i], rim_alpha)
            winding = lift[i] * 255
        for c, f, hi, fixed, bg in zip(base, flange, shine, (b, g, r), background):
            if dark:
                tone = min(255, round(c + (winding + (f - c) * rim_alpha + (hi - f) * gloss) / alpha))
            else:
                tone = min(255, round(c * value * 255 / (200 * alpha)))
            tone = (tone * (255 - a) + fixed * a + 127) // 255
            pixels.append((tone * alpha + bg * (255 - alpha) + 127) // 255)
        pixels.append(255)
    buf = lv.ffi.new('uint8_t[]', bytes(pixels))
    dsc = lv.ffi.new('lv_image_dsc_t *')
    dsc.header.magic, dsc.header.cf = 0x19, 0x11
    dsc.header.w, dsc.header.h, dsc.header.stride = size, size, size * 4
    dsc.data_size, dsc.data = len(pixels), buf
    return dsc, buf



def spool(p, x, y, s, c, empty=False, surface=BG, pressed=None):
    if empty or c is None:
        return box(p, x, y, s, s, r=CIRCLE, border=TXOFF, bw=3)
    if s in SPOOL_SIZES:
        try:
            descriptor, pixels = colored_spool(s, c, surface)
        except OSError:
            pass
        else:
            im = image_from_dsc(p, x, y, descriptor)
            rest = im._spool_pixels = descriptor, pixels
            if pressed is None and getattr(p, '_base_fill', (None,))[0] == surface:
                pressed = PRESS_COLORS.get(p._pointer)
            if pressed is not None and pressed != surface:
                variants = getattr(p, '_pressed_spools', None)
                if variants is None:
                    p._pressed_spools = variants = {}
                key = im._pointer
                variants[key] = im, rest, colored_spool(s, c, pressed)
                widget_event(im, lambda _: variants.pop(key, None), lv.EVENT_CODE.DELETE)
                if p._pointer in PRESSED_FILLS:
                    set_spool_press(p, True)
            return im
    return plain_spool(p, x, y, s, c)


def plain_spool(p, x, y, s, c):
    bw = max(4, s // 10)
    o = box(p, x, y, s, s, bg=c, r=CIRCLE, border=ring_of(c), bw=bw)
    inner = box(o, 0, 0, s - 2 * bw - 4, s - 2 * bw - 4, r=CIRCLE, border=0x000000, bw=2)
    inner.center()
    hub = box(o, 0, 0, max(6, int(s * .26)), max(6, int(s * .26)), bg=0x000000, r=CIRCLE)
    hub.center()
    return o


def pill(p, x, y, w, label, ic=None, cb=None, on=False, ic_color=None, disabled=False):
    """48-px control (64-px touch target). Icon 24 + 8 + label, left-aligned with 12 px inset."""
    o = box(p, x, y, w, TOP_H, bg=DIM if disabled else S, r=R_CTL)
    fg = TXOFF if disabled else TX
    ref = None
    cx = 14
    if ic:
        ref = icon(o, ic, 12, (TOP_H - IC_S) // 2, IC_S, ic_color if ic_color is not None else (LIGHT if on else fg))
        cx = 12 + IC_S + 8
    text(o, label, cx, ty(TOP_H / 2, 'label') + 2, 'label', fg)
    if cb and not disabled:
        tap(o, cb, S2, ext=8)   # 48 px visual, 64 px touch target
    return o, ref


def bar(p, x, y, w, h, color, track=S2, marker=True, visible=None):
    holder = box(p, x, y, w, h, bg=track, r=h // 2)
    holder.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT)
    fill = LinearFill(lv, box, holder, 0, 0, h, color)
    mark = box(p, x, y, 4, h, bg=TX, r=2) if marker else None
    displayed = None

    def draw(width):
        fill.set_width(width)
        if mark is not None:
            hidden = width in (0, w)
            if not hidden:
                mark.set_x(x + max(0, min(w - 4, width - 2)))
            files_hidden(mark, hidden)

    motion = EasedValue(MOTION, holder, draw, visible) if visible is not None else None

    def change(pct, before=None, *, snap=False):
        nonlocal displayed
        width = max(0, min(w, int(w * pct)))
        if motion is not None and not visible():
            snap = True
        catching_up = motion is not None and (motion.target != displayed or (snap and motion.value != width))
        if width == displayed and not catching_up:
            return
        if (not snap and not catching_up and displayed is not None and width not in (0, w)
                and abs(width - displayed) < PROGRESS_STEP_PX):
            return
        if before is not None:
            before(holder)
        if motion is None:
            draw(width)
        else:
            motion.set(width, snap=snap)
        displayed = width

    return fill, change


def mem_available_mb():
    try:
        with open('/proc/meminfo') as f:
            for line in f:
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) // 1024
    except Exception:
        pass
    return 999


def thumbnail_key(metadata):
    return thumbnail_paths(metadata or EMPTY)


def draw_thumbnail(o, w, h, m, small, bg=WELL, r=R_IN, outside=S, band=0):
    if m is None:
        return
    placeholder = preview_placeholder(o, w, h - band)
    source = thumbnail_source(m)
    if source and _thumb_cache is not None:
        if PROFILE_STARTUP:
            before = time.monotonic()
        files_hidden(placeholder, True)
        im = lv.image(o)
        attached = _thumb_cache.apply(im, *source, w, h, radius=r, background=bg, outside=outside,
                                      band=band, placeholder=placeholder,
                                      before_publish=lambda: _thumb_cache.before_publish(o))
        if PROFILE_STARTUP:
            startup_event('thumbnail cache request %.1fms' % ((time.monotonic() - before) * 1000))
        if attached:
            im.center()
        else:
            delete_widgets(im)
            files_hidden(placeholder, False)


def thumb_box(p, x, y, w, h, m, small=False, bg=WELL, r=R_IN, outside=S, band=0):
    holder = box(p, x, y, w, h, bg=bg, r=r)
    draw_thumbnail(holder, w, h, m, small, bg, r, outside, band)
    return holder


def files_hidden(widget, hidden):
    if hidden != widget.has_flag(lv.OBJ_FLAG.HIDDEN):
        if hidden:
            widget.add_flag(lv.OBJ_FLAG.HIDDEN)
        else:
            widget.remove_flag(lv.OBJ_FLAG.HIDDEN)


# ---------------------------------------------------------------- retained screens
class Region:
    """A small, transparent holder for widgets whose structure depends on printer data."""

    def __init__(self, parent, x, y, w, h, **style):
        self.obj = box(parent, x, y, w, h, **style)
        self.key = object()
        self.drawn = False

    def update(self, key, draw, *args, before=None, motion=None):
        if key == self.key:
            return False
        if before is not None:
            before(self.obj)
        had_content = motion is not None and self.obj.get_child_count()
        old = motion.capture(self.obj) if motion and had_content else None
        delete_widgets(self.obj, children_only=True)
        draw(self.obj, *args)
        if old is not None:
            motion.crossfade(old, self.obj)
        elif motion and self.drawn and not had_content and self.obj.get_child_count():
            motion.reveal(self.obj)
        self.key = key
        self.drawn = True
        return True


class View:
    def __init__(self, key):
        self.key = key
        self.root = lv.obj(None)
        self.root.remove_style_all()
        set_fill(self.root, BG)
        self.root.set_style_text_color(lv_color(TX), 0)
        self.root.remove_flag(lv.OBJ_FLAG.SCROLLABLE)
        self.parts = []
        # Return a monotonic wake deadline or None. Due work runs in upd.
        self.wake_deadline = None
        self.upd = []
        self.rail_labels = []
        self.cache = {}
        self.last_parts = None
        self.snapshot_revision = 0
        self.snapshot_busy = None
        self.snapshot_key = None
        self.label_log_at = {}


# ---------------------------------------------------------------- app
class App:
    def __init__(self):
        # Let the initial local status request progress alongside LVGL setup.
        tab = os.environ.get('KOBRA_TAB', 'home')   # dev: open a given tab
        self.ui_wake = WakePipe()
        self.heap_trim = HeapTrim()
        self.memory_pressure = False
        self.memory_check_at = 0.0
        self.ui_priority = UiPriority()
        self.printmode = PrintMode()
        self.memory_budget = (None if os.environ.get('KOBRA_ADAPTIVE_RAM') == '0'
                              else MemoryBudget(self.printmode.lean_requested))
        self.growth_pending = False
        self.growth_signals = None
        self.growth_previews = None
        self.growth_files_page = None
        self.growth_files_ready = False
        self.growth_rail_remaining = 0
        self.growth_rail_retry = 0
        self.visible_file_paths = frozenset()
        status_started = time.monotonic()
        self.initial_status_deadline = status_started + OFFLINE_GRACE_S
        self.moon = Moon(notify=self.ui_wake.notify, defer_background=tab != 'start')
        self.moon.live_notify = lambda: self.ui_wake.notify(LIVE_STATUS)
        if HOTPATH_TUNING:
            # Collect imports before the input device starts accepting touches.
            gc.collect()
        lv.init()
        global MOTION, _thumb_cache
        ui_type.ICONS_ = ui_type.Icons()
        self.glyph_warmup = GlyphWarmup(_fonts, font)
        if PROFILE_STARTUP:
            startup_event('LVGL and icon pack initialized')
        self.disp = lv.linux_fbdev_create()
        lv.linux_fbdev_set_file(self.disp, '/dev/fb0')
        self.disp.set_rotation(lv.DISPLAY_ROTATION._180)
        self.display_pipeline = None
        self.snapshots = None
        self.kms_loop_running = False
        self.rail_target = None
        self.rail_prepare_s = 0.0
        self.rail_prepare_reason = None
        self.rail_prepare_phases = {}
        self.rail_tap_ns = 0
        self.rail_press = None
        self.rail_files_pending = False
        self.rail_moon_view = None
        self.rail_release_work = None
        self.snapshots_enabled = os.environ.get('KOBRA_INSTANT_NAV', '1') == '1'
        self.disp.get_refr_timer().set_period(FRAME_MS)
        lv.anim_get_timer().set_period(FRAME_MS)
        self.ui_priority.bind(_before_lvgl)
        if self.ui_priority.enabled and self.ui_priority.boost_enabled:
            widget_event(self.disp, lambda _: self.ui_priority.extend(), lv.EVENT_CODE.RENDER_READY)
        self._wake_pending = False
        self.wake_deadline = 0.
        self.wake_paint = None
        self.press_flip = None
        self.press_fbdev_until = 0.0
        # Record scanout before Motion clears its press flag on REFR_READY.
        widget_event(self.disp, self.note_press_paint, lv.EVENT_CODE.REFR_READY)
        self.wake_ready_us = 0
        self.wake_trace = None
        self.brightness = BrightnessRamp(lv, self.backlight_step, backlight_can_ramp)
        MOTION = Motion(lv, self.disp, widget_event)
        self.surfaces = SurfaceMotion(MOTION, HERE, delete_widgets,
                                      lambda: not self.memory_pressure and not self.dimmed, self.touching)
        self.finish_contact_safe = safe(self.finish_contact)
        self.contact_timer = lv.timer_create(self.finish_contact_safe, FRAME_MS, None)
        self.contact_timer.pause()
        self.last_touch = time.monotonic()
        self.last_flush_at = self.last_touch
        self.idle_work_again = 0.0
        self.idle_input_ready = False
        widget_event(self.disp, self.note_flush, lv.EVENT_CODE.FLUSH_FINISH)
        self.finger = False
        self.touch_point = lv.point()
        self.contact = None
        self.contact_released = False
        self.scroll_releases = []
        self.scroll_area = lv.area()
        self.dimmed = False
        self.render_pending = False
        self.pointer = self.create_pointer()
        self.pointer.reject_press = self.reject_transition_press
        self.touch = self.pointer.indev
        self.touch.set_long_press_time(round(HOLD_SECONDS * 1000))
        self.observes_reports = hasattr(self.pointer, 'on_report')
        if self.observes_reports:
            self.pointer.on_report = safe(self.observe_report)
            self.pointer.defer_read = self.press_frame_pending
        self.reset_touch_axes()
        _thumb_cache = ThumbnailCache(
            lv, touching=lambda: self.touching() or self.modal_open() or self.dimmed or self._wake_pending,
            widget_event=widget_event, notify=self.ui_wake.notify, before_publish=self.thumbnail_changing)
        GUARD[0] = self.guard
        for code, fn in ((lv.EVENT_CODE.PRESSED, self._down), (lv.EVENT_CODE.RELEASED, self._up)):
            try:
                widget_event(self.touch, lambda e, fn=fn: fn(), code)
            except Exception:
                log.warning('indev events unavailable')
        if PROFILE_STARTUP:
            startup_event('LVGL and input initialized')
        self.tab = 'home'
        self.ctl_tab = 'heat'
        self.browse = False        # user left the print screen via Menu
        self.in_print = False
        self.print_seq = 0         # bumps each time a print starts (seen by us)
        self.print_eta = PrintETA()
        self.done_seen = 0         # print_seq whose Done screen was dismissed
        self.err_seen = None       # print_seq whose print error was dismissed
        self.paused_by_user = False
        self.heat_progress = {}
        self.heating_heater = None
        self.last_print = None     # {'file','result','duration','progress'}
        self.cur = {}              # live info about the running print
        self.sel_slot = 0
        self.start_file = None
        self.started_file = None   # what we last asked the printer to print
        self.files_page = 0
        self.sort = 'new'
        self.overrides = {}        # path -> {tool: gate} chosen on the Start screen
        self.dry_started = None    # (time, minutes) when this screen started the dryer
        self.dry_command = None
        self.overlay = None
        self.overlay_scroll = None
        self.overlay_update = None
        self.startup_since = None
        self.attn = None
        self.targets = {}          # heater -> last requested target and command, for stepping
        self.temperature_steps = {}
        self.pending = None
        self.resume_warning = None  # (slot, needs a fresh Loaded transition)
        self.toast_obj = None
        self.toast_key = None
        self.toast_modal = False
        self.error_context = None
        self.first_frame_rendered = False
        self.supervisor_ready = os.environ.get('KOBRA_UI_READY')
        self.home_scanned_out = False
        self.home_reported = False
        self.reboot_pending = False
        self.boot_player_pending = bool(os.environ.get('KOBRA_BOOT_STAGE'))
        self.boot_reveal = None
        self.scr = None
        self.view = None
        self.screens = {}
        self.current = None
        self.prebuild_views = [BROWSE_VIEWS['files'], *[key for key in BROWSE_TABS
                                                               if key != BROWSE_VIEWS['files']]]
        if HOTPATH_TUNING:
            self.gc_startup_pending = True
            gc.set_threshold(GC_YOUNG_THRESHOLD, 20, 20)
        self.prebuild_at = float('inf')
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
        self.frame_pending = self.last_live_pending = None
        self.last_live_commands = self.moon.command_version
        self.fails = []
        self.stock_watch = None
        self.update_deadline = 0.0
        self.update_timer = lv.timer_create(safe(self.update_due), 0, None)
        _thumb_cache.enable_files(
            os.path.join(self.moon.cache_dir, 'files-xrgb-v1'),
            idle=self.growth_input_idle, quiet=IDLE_TOUCH_GAP)
        self.files_thumbs = _thumb_cache.files
        self.moon.validate_plate = _thumb_cache.validate_plate
        _thumb_cache.tint_running = self.tint_child_running
        self.files_flip_backend = None
        self.files_flip_receipts = {}
        self.files_cache_lean = self.printmode.lean_requested()
        self.files_thumbs.set_lean(self.files_cache_lean)
        self.lean_cache_shed = False
        if self.memory_budget is not None:
            register_asset_caches(self, _thumb_cache, home=BROWSE_VIEWS['home'], files=BROWSE_VIEWS['files'])
            self.growth_timer = lv.timer_create(safe(self.service_growth), 1, None)
            self.growth_timer.pause()
            self.pressure_timer = lv.timer_create(safe(self.service_pressure), 40, None)
            self.pressure_timer.pause()
            self.files_thumbs.profile_growth = self.files_growth_allowed
            self.files_thumbs.admit_speculative = self.memory_budget.can_grow
            _thumb_cache.can_grow = self.memory_budget.can_grow
            _thumb_cache.make_visible_room = self.make_foreground_memory_room
            _thumb_cache.adaptive_growth = True
            _thumb_cache.growth_idle = self.growth_input_idle
            _thumb_cache.notify_growth = lambda: self.ui_wake.notify(GROWTH_READY)
            _thumb_cache.notify_eviction = lambda: self.ui_wake.notify(GROWTH_INVALIDATED)
            self.moon.prefetch_idle = self.growth_metadata_allowed
            self.moon.prefetch_visible = self.prefetched_metadata_visible
            self.moon.prefetch_notify = self.notify_prefetched_metadata
        if tab == 'start':
            for _ in range(40):
                if self.moon.files:
                    break
                time.sleep(.25)
            self.start_file = self.moon.files[int(os.environ.get('KOBRA_FILE', '0'))]['path'] if self.moon.files else None
        self.tab = tab
        deadline = (time.monotonic() if self.boot_player_pending or tab == 'start' else status_started) + .35
        if not self.moon.state.get('online'):
            self.moon.wait_initial_status(max(0., deadline - time.monotonic()))
        widget_event(self.disp, self.startup_frame, lv.EVENT_CODE.REFR_READY)
        self.update_priority()
        if PROFILE_STARTUP:
            build = time.monotonic()
        self.render()
        if PROFILE_STARTUP:
            startup_event('first view built: %s (%.1fms)' % (self.view[1], (time.monotonic() - build) * 1000))
            setup = time.monotonic()
        # The optional player has released fb0 before we snapshot it into KMS pages.
        self.display_pipeline = self.create_display_pipeline()
        if PROFILE_STARTUP:
            mode = self.display_pipeline.mode if self.display_pipeline is not None else 'stock fbdev'
            startup_event('display pipeline initialized (%s, %.1fms)' % (mode, (time.monotonic() - setup) * 1000))
        self.show_bright_frame()
        self.heap_trim.start(lv, self, busy=self.memory_trim_busy)
        if self.memory_budget is not None:
            self.memory_budget.start(lambda: self.ui_wake.notify(MEMORY_CHANGED))
            self.rearm_growth()

    def startup_frame(self, _event):
        if self.view is None:
            return
        home = self.view == BROWSE_VIEWS['home'] and self.failed_view is None
        if self.first_frame_rendered and not home:
            return
        # A successful KMS completion here is the first visible frame, rather
        # than just the end of LVGL drawing into the back page.
        scanout_ns = self.display_pipeline.present(wait_all=True) if self.display_pipeline is not None else None
        if not self.first_frame_rendered:
            if PROFILE_STARTUP:
                startup_event('first complete frame: %s (%s)' %
                              (self.view[1], 'KMS' if scanout_ns is not None else 'fbdev flush'),
                              scanout_ns / 1e9 if scanout_ns is not None else None)
            reveal = self.boot_reveal
            if scanout_ns is not None and reveal and reveal.buffer is not None:
                frame = reveal.frame
                startup_event('boot handoff frame=%d digest=%s last_fb0_ns=%d first_kms_ns=%d'
                              % (frame.index, frame.digest, frame.monotonic_ns, scanout_ns))
            self.first_frame_rendered = True
            self.update_priority()
            self.ui_priority.first_frame()
            self.moon.start_background()
            startup_event('first LVGL frame rendered: %s' % self.view[1])
        if home:
            if not self.home_reported:
                self.home_reported = True
                startup_event('home rendered', scanout_ns / 1e9 if scanout_ns is not None else None)
                self.request_update()
            self.home_scanned_out |= scanout_ns is not None
            if self.supervisor_ready is None or self.display_pipeline is None or not self.display_pipeline.atomic:
                self.disp.remove_event_cb_with_user_data(self.startup_frame, None)

    def create_display_pipeline(self):
        try:
            return DisplayPipeline(lv, self.disp, W, H, widget_event=widget_event, touching=self.touching)
        except (AttributeError, OSError, ValueError) as error:
            log.info('Using the Rinkhals fbdev flush: %s', error)
            return None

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
    def offline_deadline(self):
        if self.moon.state.get('online'):
            return None
        if not self.moon.last_online:
            return self.initial_status_deadline
        since = self.moon.offline_since
        return since + OFFLINE_GRACE_S if since is not None else None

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
        deadline = self.offline_deadline()
        if deadline is not None and time.monotonic() < deadline and self.moon.last_online:
            return dict(self.moon.last_online, stale=True)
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
                    out.append({'c': c if c is not None else 0x5c626b, 'color_missing': c is None,
                                'mat': materials[i] or '?',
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
        self.requested_target(obj, tt)
        return t, tt

    def requested_target(self, obj, confirmed):
        p = self.targets.get(obj)
        if p is None:
            return confirmed
        target, command = p
        if abs(target - confirmed) < .5 or time.monotonic() >= command.started + 4:
            self.targets.pop(obj, None)
            return confirmed
        return target

    def printing(self):
        return self.pstate() in ACTIVE

    # ---------------------------------------------------------------- touch / backlight
    def create_pointer(self):
        return QueuedPointer(lv, self.disp, W, H, self.wake_on_press)

    def reject_transition_press(self, timestamp_us):
        return (self.surfaces.unpainted
                or (self.snapshots is not None and self.snapshots.reject_press(timestamp_us)))

    def guard(self, for_press=False):
        if self.dimmed or getattr(self, '_wake_pending', False):
            return True
        if not self.moon.state.get('online') and self.view != VIEWS['offline']:
            return True
        if for_press and self.contact is not None:
            self.sample_contact()
            return self.contact.dragged
        return False

    def wake_on_press(self):
        self.last_touch = time.monotonic()
        report_us = getattr(self.pointer, 'press_timestamp_us', None)
        if self.dimmed:
            self.wake('touch', report_us)
            return True
        if self._wake_pending or (report_us is not None and report_us < self.wake_ready_us):
            return True
        if self.memory_budget is not None:
            home = self.screens.get(BROWSE_VIEWS['home'])
            if (hero := getattr(home, 'hero3d', None)) is not None:
                hero.stop_tint()
        if self.snapshots is not None:
            self.snapshots.note_input(self.last_touch)
        return False

    def touch_pressed(self):
        return self.touch.get_state() == lv.INDEV_STATE.PRESSED.value

    def note_press_paint(self, _):
        if not MOTION.press_pending:
            return
        display = self.display_pipeline
        scanout = display.scanout if display is not None else None
        if scanout is not None:
            if self.contact is None or not self.contact.drag_target(CONTACT_PRESS):
                self.press_flip = scanout, scanout.submitted_flips
        else:
            # Fbdev gives no completion event. Keep the pixels valid for a
            # complete sweep of the panel before dispatching another report.
            self.press_fbdev_until = time.monotonic() + PANEL_PERIOD_S

    def press_frame_pending(self):
        if MOTION.press_pending:
            return True
        if self.press_flip is not None:
            scanout, flip = self.press_flip
            if scanout.completed_flips >= flip:
                self.press_flip = None
            elif self.display_pipeline.scanout is scanout:
                return True
            else:
                # DisplayPipeline invalidates the screen when KMS falls back.
                self.press_flip = None
                MOTION.request_press_frame()
                return True
        if self.press_fbdev_until:
            if time.monotonic() < self.press_fbdev_until:
                return True
            self.press_fbdev_until = 0.0
        return False

    def read_touch(self):
        self.touch.read()
        if MOTION.press_pending:
            # Paint after LVGL has dispatched PRESSED to both the fill and hold
            # indicator, before timers or any buffered up event can replace it.
            lv._lvgl.lv_refr_now(self.disp._pointer)
        if self.rail_target is not None and self.contact is not None and self.contact_released:
            # LVGL has finished RELEASED and CLICKED. Start navigation before
            # unrelated timers can enqueue another frame ahead of the slide.
            self.finish_contact_safe(self.contact_timer)

    def touching(self):
        # Keep the dispatch in flight until LVGL delivers the release or the timer observes it.
        return self.finger or self.touch_pressed()

    def point(self):
        self.touch.get_point(self.touch_point)
        p = self.touch_point._pointer[0]
        return p.x, p.y

    def _down(self):
        # LVGL can announce a new target as a drag crosses widgets.
        first = not self.finger
        if DEBUG:
            try:
                log.info('dbg indev down dimmed=%s', self.dimmed)
                log.info('dbg point %d,%d', *self.point())
            except Exception as e:
                log.info('dbg down %s', e)
        self.finger = True
        self.last_touch = time.monotonic()
        if first and not self.observes_reports:
            self.start_contact(*self.point(), time.monotonic_ns() // 1000)

    def _up(self):
        if not self.observes_reports:
            self.sample_contact()
            self.release_contact(time.monotonic_ns() // 1000)
        self.finger = False
        self.last_touch = time.monotonic()
        self.contact_timer.ready()    # runs after LVGL has delivered RELEASED and CLICKED

    def observe_report(self, report):
        if report is None:
            self.rail_press = None
            cancel_contact_press()
            contact, self.contact = self.contact, None
            if contact is not None:
                if contact.files_view is not None:
                    self.reset_files_motion(contact.files_view)
                if contact.scroll is not None and self.active_scroll() is contact.scroll:
                    contact.scroll.release(MOTION, 0, False)
            self.contact_timer.ready()
            return
        x, y, down, us = report
        self.ui_priority.extend()
        if not down:
            self.last_touch = time.monotonic()
        # QueuedPointer has calibrated the sample. LVGL rotates the same point
        # by 180 degrees before hit testing.
        x, y = W - 1 - x, H - 1 - y
        if down and (self.contact is None or self.contact_released):
            self.start_contact(x, y, us)
        elif self.contact is not None and not self.contact_released:
            self.move_contact(x, y, us)
            if not down:
                self.release_contact(us)
                self.contact_timer.ready()
            elif self.contact.dragged and (self.contact.files_view is not None or self.contact.scroll is not None):
                # The input callback may drain several reports. Paint the newest
                # one in this handler pass, keeping all timestamps for velocity.
                self.contact_timer.ready()

    def active_scroll(self):
        if self.modal_open():
            return self.overlay_scroll
        return getattr(self.current, 'list_scroll', None)

    def start_contact(self, x, y, us):
        self.rail_press = None
        self.ui_priority.interaction()
        if not self.printmode.lean and (hero := self.active_home_hero()) is not None:
            hero.interaction(True)
        if self.snapshots is not None:
            self.snapshots.cancel()
        view = scroll = None
        caught = False
        if not self.guard():
            if self.view == BROWSE_VIEWS['files'] and not self.modal_open():
                surface = self.current.files_drag_surface
                surface.get_parent().get_coords(self.scroll_area)
                area = self.scroll_area._pointer[0]
                if area.x1 <= x <= area.x2 and area.y1 <= y <= area.y2:
                    view = self.current
                    caught = MOTION.stop(surface)
            elif (active := self.active_scroll()) is not None and active.contains(self.scroll_area, x, y):
                scroll = active
                caught = MOTION.stop(scroll.content)
        self.contact = Contact(x, y, us, view, scroll)
        self.contact.caught = caught
        self.contact.dragged = caught    # A touch that stops motion cannot activate a button.
        self.contact_released = False
        self.moon.set_touching(True)
        self.contact_timer.reset()
        self.contact_timer.resume()

    def sample_contact(self):
        if not self.observes_reports and self.contact is not None:
            self.move_contact(*self.point(), time.monotonic_ns() // 1000)

    def move_contact(self, x, y, us):
        contact = self.contact
        dragged = contact.dragged
        contact.move(x, y, us)
        if not dragged and contact.dragged:
            self.rail_press = None
            cancel_contact_press()

    def release_contact(self, us):
        contact = self.contact
        self.contact_released = True
        if contact is not None and contact.dragged and (contact.files_view is not None or contact.scroll is not None):
            self.scroll_releases.append((contact, us))

    def files_tap(self):
        return self.contact is None or not self.contact.dragged

    def shift_files(self, view, offset):
        return move_grids(self, view, offset)

    def clear_files_preview(self, view):
        clear_grid_image(self, view.files_grid)
        if view.files_preview is not None:
            delete_widgets(view.files_preview)
            view.files_preview = None
            view.files_preview_tiles = ()
            view.files_preview_delta = 0

    def reset_files_motion(self, view):
        MOTION.stop(view.files_drag_surface)
        self.clear_files_preview(view)
        if self.shift_files(view, 0):
            MOTION.request_frame()

    def prepare_files_preview(self, view, delta, *, refresh=False):
        if not refresh and delta == view.files_preview_delta:
            return
        if view.files_preview is None:
            view.files_preview, view.files_preview_tiles = make_grid(self, view.files_drag_surface, 0,
                                                                    view.files_pitch - G)
        fill_preview(self, view, delta)

    def finish_contact(self, _):
        if self.touch_pressed():
            self.sample_contact()
            contact = self.contact
            if contact is not None and not self.guard():
                scroll = contact.scroll
                if (contact.files_view is not None and self.current is contact.files_view and not self.modal_open()):
                    view = contact.files_view
                    if not contact.caught:
                        delta = 1 if contact.page_x < contact.x0 else -1
                        can_turn = delta in view.files_arrows
                        offset = contact.visual_offset(can_turn, view.files_pitch)
                        if offset and can_turn:
                            self.prepare_files_preview(view, delta)
                        if self.shift_files(view, offset):
                            MOTION.request_frame()
                elif scroll is not None and self.active_scroll() is scroll and contact.axis == scroll.axis:
                    scroll.pull(contact.scroll_position())
                # LVGL schedules the damaged viewport at its normal refresh cadence.
            return
        if self.finger:
            self._up()    # releasing outside a clickable target may not send RELEASED
        self.contact_timer.pause()
        self.rail_press = None
        self.contact = None
        hero = self.active_home_hero() if not self.printmode.lean else None
        if self.rail_target is not None and self.render_pending and self.kms_loop_running:
            # Metadata and the source hero can resume once scanout owns the endpoint.
            self.rail_release_work = (hero,)
        else:
            self.finish_release_work(hero)
        releases, self.scroll_releases = self.scroll_releases, []
        for contact, us in releases:
            if contact.files_view is not None and self.current is contact.files_view and not self.modal_open():
                if self.guard():
                    self.reset_files_motion(contact.files_view)
                    continue
                self.snap_files(contact, us)
            elif (scroll := contact.scroll) is not None and self.active_scroll() is scroll:
                allowed = not self.guard()
                if allowed and contact.axis == scroll.axis:
                    scroll.pull(contact.scroll_position())
                scroll.release(MOTION, contact.scroll_velocity(us) if allowed else 0,
                               allowed and self.printmode.speculative)
        if self.render_pending:
            self.render()
        if self.memory_budget is not None:
            self.growth_previews = None
            self.schedule_growth()
        self.request_update()

    def finish_release_work(self, hero):
        self.rail_release_work = None
        self.moon.set_touching(False)
        if hero is not None and not self.printmode.lean:
            hero.interaction(False)

    def snap_files(self, contact, us):
        animate = self.printmode.speculative
        _, delta, _ = contact.release(us)
        view = contact.files_view
        offset = view.files_drag_x
        spec = SETTLE
        turn = not contact.caught and delta in view.files_arrows
        if turn:
            if animate:
                self.prepare_files_preview(view, delta)
                pitch = view.files_pitch
                # Rebase both grids around the incoming page without moving either on screen.
                view.files_grid.set_x(pitch * (1 - delta))
                view.files_preview.set_x(pitch)
                view.files_grid, view.files_preview = view.files_preview, view.files_grid
                view.files_tiles, view.files_preview_tiles = view.files_preview_tiles, view.files_tiles
                view.files_preview_delta = -delta
                offset += delta * pitch
                self.shift_files(view, offset)
                if offset * delta > 0:
                    spec = FLICK
            self.files_turn(delta, swipe=True)
        if animate and offset:
            MOTION.start(view.files_drag_surface, lambda t: self.shift_files(view, round(offset * (1 - t))),
                         spec, done=lambda: finish_preview(self, view), after_paint=turn)
        elif offset or not animate:
            self.reset_files_motion(view)

    def backlight(self, v):
        return set_backlight(v)

    def backlight_step(self, value):
        written = self.backlight(value)
        if value == 255 and self.wake_trace is not None:
            source, started_ns = self.wake_trace
            elapsed = (time.monotonic_ns() - started_ns) / 1e6
            log.info('[wake] %s %s %.1fms', source, 'full brightness requested' if written is not False
                     else 'full brightness write failed', elapsed)
            self.wake_trace = None
        return written

    def dim(self):
        self.dimmed = True
        if (hero := self.active_home_hero()) is not None:
            hero.suspend()
            hero.stop_tint()
        self.brightness.fade_to(DIM_LEVEL, BACKLIGHT_DIM_S)

    def wake(self, source='attention', report_us=None):
        if DEBUG:
            log.info('dbg wake')
        if PROFILE_WAKE:
            clock = 'evdev' if report_us is not None else 'dispatch'
            self.wake_trace = f'{source}/{clock}', report_us * 1000 if report_us is not None else time.monotonic_ns()
        self._wake_pending = True
        self.dimmed = False
        self.last_touch = time.monotonic()
        self.wake_deadline = self.last_touch + WAKE_FRAME_TIMEOUT_S
        self.wake_paint = None
        self.request_update()

    def present_current_frame(self, *, wait=True):
        display = self.display_pipeline
        if display is not None:
            display.service()
        kms = display is not None and display.drm_fd is not None
        lv.refr_now(self.disp)
        if display is None:
            return False
        if wait:
            display.present(wait_all=True)
        if kms and display.drm_fd is None:
            # A failed flip switches the display to fbdev and requests a redraw.
            display.service()
            lv.refr_now(self.disp)
        return display.drm_fd is not None

    def show_bright_frame(self):
        self.present_current_frame()
        self.backlight(255)
        self.request_update()

    def service_display_wake(self):
        transitioning = self.snapshots is not None and self.snapshots.transition is not None
        if transitioning:
            self.snapshots.cancel()
        expired = time.monotonic() >= self.wake_deadline
        if not expired:
            display = self.display_pipeline
            scanout = display.scanout if display is not None else None
            if transitioning or (scanout is not None and scanout.busy):
                return
            if self.wake_paint is None or self.wake_paint[0] is not scanout:
                # Resolve printer attention while the old frame is still dim.
                safe(self.update_due)(self.update_timer)
                kms = self.present_current_frame(wait=False)
                scanout = display.scanout if display is not None else None
                self.wake_paint = scanout, 0. if kms else time.monotonic() + PANEL_PERIOD_S
            if (scanout is not None and scanout.busy) or time.monotonic() < self.wake_paint[1]:
                return
        else:
            log.warning('Wake frame deadline expired; restoring brightness on the current scanout')
        available_ns = time.monotonic_ns()
        self.wake_ready_us = available_ns // 1000
        self._wake_pending = False
        self.wake_paint = None
        if self.wake_trace is not None:
            source, started_ns = self.wake_trace
            event = 'frame deadline expired' if expired else 'first interactive frame'
            log.info('[wake] %s %s %.1fms', source, event, (available_ns - started_ns) / 1e6)
        self.brightness.fade_to(255, BACKLIGHT_WAKE_S, immediate=not expired)
        if self.memory_budget is not None:
            self.schedule_growth()
        self.request_update()

    def hard_exit(self, code):
        try:
            if self.display_pipeline is not None:
                self.display_pipeline.close()
        finally:
            self.backlight(255)
            os._exit(code)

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
        if ps != 'paused':
            self.paused_by_user = False
        if ps in ACTIVE:
            fn = self.cur_file()
            if not self.in_print or self.cur.get('file') != fn:   # a new print began (panel, slicer, anywhere)
                self.in_print = True
                self.print_seq += 1
                self.browse = False
                self.cur = {'file': fn}
                self.resume_warning = None
            if self.resume_warning is not None:
                self.update_resume_warning(st)
            self.cur['progress'] = self.progress()
            self.cur['duration'] = num(pst.get('print_duration'))
            return 'browse' if self.browse else 'print'
        if self.in_print:   # the print just ended
            self.in_print = False
            self.resume_warning = None
            res = ps if ps in ('complete', 'cancelled', 'error') else (
                'complete' if self.cur.get('progress', 0) >= .995 else 'cancelled')
            duration = num(pst.get('print_duration'), self.cur.get('duration', 0))
            self.last_print = dict(self.cur, duration=duration, result=res, end=time.time())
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
        st = self.st()
        done = st.get('online') and not st.get('stale') and (
            (k == 'start' and self.cur_file() == self.started_file and
             (ps in ACTIVE or (ps == 'cancelled' and p['command'].finished and
                               st['print_stats'] != p['prior_stats']))) or
            (k == 'pause' and ps == 'paused') or (k == 'resume' and ps == 'printing') or
            (k == 'cancel' and ps not in ACTIVE))
        failed = p['command'].failed
        late = p['command'].finished and time.monotonic() >= p['t'] + (100 if k == 'start' else 40)
        if done or failed or late:
            self.pending = None
            if k == 'pause' and done:
                self.paused_by_user = True
            if done and p.get('resume_warning') is not None and p['override_file'] == self.cur_file():
                self.resume_warning = p['resume_warning']
                self.update_resume_warning(self.st())
            if k == 'start':
                self.started_file = None
            if late and not done and not failed:
                msg = {'start': 'Start unconfirmed', 'pause': 'Pause unconfirmed',
                       'resume': 'Resume unconfirmed', 'cancel': 'Stop unconfirmed'}[k]
                self.moon.notice = (msg, True, time.monotonic(), k, None, msg, k)
            return None
        return k

    def update_resume_warning(self, state):
        if state.get('stale'):
            return
        slot, waiting_for_unload = self.resume_warning
        mmu = state.get('mmu') or EMPTY
        filament = str(mmu.get('filament', '')).casefold()
        if filament == 'unloaded' or (filament == 'loaded' and mmu.get('gate') != slot):
            self.resume_warning = slot, False
        elif loaded_gate(mmu) == slot and not self.moon.filament_moving(state):
            if not waiting_for_unload or self.moon.runout_status(state)[2]:
                self.resume_warning = None

    def act(self, kind, *, runout_hold=None, **kw):
        if DEBUG:
            log.info('dbg act %s', kind)
        if kind in PENDING_LABELS:
            state = self.pstate()
            if (state not in ACTIVE or self.pending_kind() == kind or
                    (kind == 'pause' and state != 'printing') or
                    (kind == 'resume' and (state != 'paused' or self.moon.busy.get('filament') or
                                           not self.moon.resume_allowed(self.st(), runout_hold=runout_hold)))):
                return
        pending = {}
        if kind == 'resume' and runout_hold is not None:
            kw['runout_hold'] = runout_hold
            state = self.st()
            _, slot, recovered = self.moon.runout_status(state)
            if slot is not None and not recovered:
                mmu = state.get('mmu') or EMPTY
                # Inserting a spool can reveal a stale Loaded reading from before the runout.
                waiting_for_unload = mmu.get('gate') == slot and str(mmu.get('filament', '')).casefold() == 'loaded'
                pending['resume_warning'] = slot, waiting_for_unload
                pending['override_file'] = self.cur_file()
        if kind == 'start':
            # A retry can begin while the last job still reports cancelled.
            pending['prior_stats'] = self.st().get('print_stats')
            self.update_priority(command_pending=True)
        command = self.moon.send(kind, **kw)
        if command is not None:
            pending.update(kind=kind, t=command.started, command=command)
            self.pending = pending
            if kind == 'start':
                self.started_file = kw['filename']
                self.browse = False
                self.tab = 'home'
            self.render()

    def offline_long(self):
        now = time.monotonic()
        off, su = self.moon.offline_since, self.startup_since
        return (off is not None and now >= off + 45) or (su is not None and now >= su + 90)

    def booting(self):
        st = self.st()
        wh = st.get('webhooks') or {}
        return wh.get('state') == 'startup' or (st.get('booting') and self.moon.offline_since is None)

    def go(self, tab=None):
        if tab:
            self.tab = tab
        self.render()

    def nav(self, k, *, rail=False):
        self.cancel_rail_nav('superseded')
        self.tab = k
        if rail:
            self.rail_target = BROWSE_VIEWS[k]
            self.rail_prepare_s = 0.0
            self.rail_prepare_reason = None
            self.rail_prepare_phases = {}
            self.rail_tap_ns = time.monotonic_ns()
            press = self.rail_press
            if press is not None and press[:3] == (self.contact, self.current, self.rail_target):
                phases = press[4]
                self.rail_prepare_phases.update(('press_' + phase, value) for phase, value in phases.items())
            if self.snapshots is not None:
                self.render_pending = True
                self.contact_timer.ready()
                return
        self.render()

    def note_rail_press(self, event, key):
        rail = self.snapshots
        if (rail is None or not rail.repair_enabled or rail.transition is not None or self.contact is None
                or self.view not in rail.keys or self.view == key or rail.backend is None or self.guard(True)):
            return
        if event.get_current_target_obj()._pointer not in PRESSED_FILLS:
            return
        self.rail_press = (self.contact, self.current, key, time.monotonic(), {})

    def lose_rail_press(self, _event):
        self.rail_press = None

    def service_rail_press(self):
        press = getattr(self, 'rail_press', None)
        if press is None or press[4] or self.contact_released or not self.touching():
            return
        contact, source, key, pressed_at, phases = press
        if contact is not self.contact or contact.dragged or source is not self.current:
            self.rail_press = None
            return
        rail = self.snapshots
        if (rail is None or (backend := rail.backend) is None or backend.busy
                or not pressed_at < self.last_flush_at <= backend.last_scanout_at
                or self.idle_input_pending()):
            return
        phases['total'] = 0.0  # Try once, after the pressed fill reaches scanout.
        screen = self.screens.get(key)
        if (screen is None or self.guard(True) or self.modal_open() or self.toast_obj is not None
                or self.memory_pressure or self.printmode.lean_requested() or not rail.allow_effect()
                or self.frame_pending is not None):
            return
        state = self.st()
        previous_state, self._state = self._state, state
        started = time.monotonic()
        try:
            if (not self.can_project_rail_labels(screen)
                    or any(ptr in PRESS_RELEASES or ptr in PRESSED_FILLS for ptr in screen.rail_buttons)):
                return
            entry = rail.entries.get(key)
            if (entry is None or entry.screen is not screen or entry.view_key != rail.view_key(screen)
                    or entry.stamp != self.snapshot_stamp(screen) or entry.damage is None or entry.damage.blocked):
                return
            if not rail.candidate(source, screen, self.parts_changed, self.snapshot_stamp):
                _, _, phases['result'] = rail.refresh_for_tap(
                    screen, self.project_rail_labels, self.snapshot_stamp, self.parts_changed,
                    started + rail.prepare_budget, phases)
        except Exception:
            log.exception('Cannot prepare pressed rail destination')
        finally:
            self._state = previous_state
            phases['total'] = time.monotonic() - started

    def cancel_rail_nav(self, reason):
        if getattr(self, 'rail_target', None) is not None:
            self.log_rail_nav(self.rail_target[1], 'cut', reason)
            self.rail_target = None

    def log_rail_nav(self, tab, effect, reason):
        phases = getattr(self, 'rail_prepare_phases', {})
        total = getattr(self, 'rail_prepare_s', 0) * 1000
        if effect == 'slide':
            scanout = getattr(self.snapshots, 'backend', None)
            transition = getattr(scanout, '_transition', None)
            trace = getattr(transition, 'trace', None)
            if trace is not None:
                trace.token = getattr(self, 'rail_tap_ns', 0)
        # The panel's existing trace reader matches this message template.
        log.info('rail nav tab=%s effect=%s reason=%s render_ms=%.2f', tab, effect, reason, total)
        log.info('rail prep tab=%s effect=%s reason=%s tap_ns=%d fallback=%s '
                 'projection_ms=%.3f clip_ms=%.3f sync_ms=%.3f full_ms=%.3f total_ms=%.3f '
                 'projection_cpu_ms=%.3f press_result=%s press_projection_ms=%.3f '
                 'press_projection_cpu_ms=%.3f press_clip_ms=%.3f press_sync_ms=%.3f press_total_ms=%.3f',
                 tab, effect, reason, getattr(self, 'rail_tap_ns', 0), phases.get('fallback', 'none'),
                 phases.get('projection', 0) * 1000, phases.get('clip', 0) * 1000,
                 phases.get('sync', 0) * 1000, phases.get('full', 0) * 1000, total,
                 phases.get('projection_cpu', 0) * 1000, phases.get('press_result', 'none'),
                 phases.get('press_projection', 0) * 1000, phases.get('press_projection_cpu', 0) * 1000,
                 phases.get('press_clip', 0) * 1000,
                 phases.get('press_sync', 0) * 1000, phases.get('press_total', 0) * 1000)

    def desired_view(self):
        state = self.st()
        reveal = self.boot_reveal
        boot_waiting = self.boot_player_pending or (self.view == BOOT_VIEW and reveal and reveal.buffer is not None)
        if boot_waiting and waiting_for_printer(state) and time.monotonic() < self.initial_status_deadline:
            return BOOT_VIEW
        if (not state.get('online') and not self.moon.last_online
                and (not self.first_frame_rendered or time.monotonic() < self.initial_status_deadline)):
            return BROWSE_VIEWS['home']
        mode = self.mode()
        if mode != 'browse':
            return VIEWS[mode]
        return BROWSE_VIEWS.get(self.tab) or ('browse', self.tab)  # includes the developer override

    def render(self, view=None):
        """Show a view on explicit navigation or a printer mode transition."""
        if self.touching():
            self.render_pending = True
            return
        if view is not None:   # tick already resolved the current state and pending action
            self.commit_view(view)
            return
        self._state = self.st()
        try:
            self.frame_pending = self.pending_kind()
            self.commit_view(self.desired_view())
        finally:
            self._state = None

    def commit_view(self, view):
        if view == self.view and self.modal_open():
            self.render_pending = True
            self.refresh_overlay()
            if self.modal_open():
                return
        self.render_pending = False
        if self.view is not None and self.view != view and self.view[1] in ('files', 'start'):
            self.heap_trim.request()
        self.show_view(view)

    def show_view(self, view):
        if self.view == BROWSE_VIEWS['files'] and view != self.view:
            self.reset_files_motion(self.current)
        if self.rail_target is not None and view != self.rail_target:
            self.cancel_rail_nav('destination-changed')
        if view == BOOT_VIEW:
            if self.view == BOOT_VIEW:
                return
            bridge = View(BOOT_VIEW)
            if self.activate_view(bridge):
                self.screens[BOOT_VIEW] = bridge
                self.use_view(bridge)
                self.view = BOOT_VIEW
                return
            delete_widgets(bridge.root)
            view = self.desired_view()
        elif self.view == BOOT_VIEW:
            self.screens.pop(BOOT_VIEW, None)
        name = view[1]
        moon_view = 'move' if name == 'controls' and self.ctl_tab == 'move' else name
        previous = self.current
        screen = self.screens.get(view)
        if screen is not previous:
            self.ui_priority.interaction()
        snapshots = self.snapshots
        entry = None
        projected = False
        rail_tap = view == self.rail_target
        defer_subscription = (rail_tap and screen is not previous and snapshots is not None
                              and snapshots.repair_enabled)
        if not defer_subscription:
            self.rail_moon_view = None
            self.moon.set_view(moon_view)
        rail_reason = 'already-visible' if screen is previous else 'display-unavailable'
        rail_effect = 'cut'
        if snapshots is not None:
            snapshots.waiting = False
            if rail_tap and screen is not previous:
                try:
                    entry, projected, rail_reason = self.rail_destination(snapshots, previous, screen)
                except BootOwnershipError:
                    raise
                except Exception:
                    self.rail_target = None
                    self.log_rail_nav(name, 'cut', 'projection-error')
                    self.view_failed(view, screen, previous)
                    return
                if entry is not None and not snapshots.start(previous, entry):
                    if snapshots.backend is not None:
                        snapshots.waiting = self.render_pending = True
                        return
                    entry = None
                    rail_reason = 'display-unavailable'
                if entry is not None:
                    if snapshots.transition is not None:
                        rail_effect = snapshots.effect
                        if (getattr(self.display_pipeline, 'native_transition', False) and self.kms_loop_running
                                and not self.pointer.reports.queue):
                            self.display_pipeline.service_rail_transition(self.pointer.fd, self.ui_wake.fd,
                                                                          during_commit=True)
                            if snapshots.transition is None:
                                entry, rail_effect, rail_reason = None, 'cut', 'display-unavailable'
                    elif snapshots.effect != 'cut':
                        rail_reason = 'compositor-fallback'
            if entry is None and screen is not previous:
                snapshots.cancel()
                if snapshots.pipelined_active:
                    snapshots.waiting = self.render_pending = True
                    return
                self.display_pipeline.resume_flushes()
                snapshots.transition = None
        self.rail_target = None
        try:
            if defer_subscription and rail_effect != 'slide':
                self.rail_moon_view = None
                self.moon.set_view(moon_view)
            if screen is not previous:
                self.close_overlay()
                if self.toast_modal:
                    self.hide_toast(immediate=True)
                elif self.toast_obj is not None:
                    self.hide_toast(immediate=True)
                    self.toast_key = None
                self.surfaces.clear_exit()
                self.surfaces.clear_copies()
            if screen is None:
                screen = View(view)
                self.use_view(screen)
                getattr(self, 'scr_' + name)()
                self.screens[view] = screen
            else:
                self.use_view(screen)
            if entry is not None:
                snapshots.activate(screen)
            changed = False
            if not projected or (entry is None and self.parts_changed(screen)):
                changed = self.refresh_parts()
                self.refresh_labels()
            if entry is not None:
                if rail_effect != 'slide':
                    self.scr.update_layout()
                if snapshots.transition is None:
                    MOTION.request_frame()
            elif screen is not previous:
                self.activate_view(screen)
            elif changed:
                self.scr.update_layout()
            if self.view != view:
                departed_files = self.view == BROWSE_VIEWS['files']
                self.view = view
                if name == 'files' or departed_files:
                    if rail_effect == 'slide':
                        self.rail_files_pending = True
                    else:
                        self.request_files_window(shown=name == 'files')
            self.failed_view = None
            self.view_failure_count = 0
            if defer_subscription and rail_effect == 'slide':
                self.rail_moon_view = moon_view
            if rail_tap:
                self.log_rail_nav(name, rail_effect, rail_reason)
        except BootOwnershipError:
            raise
        except Exception:
            if rail_tap:
                self.log_rail_nav(name, 'cut', 'view-error')
            self.view_failed(view, screen, previous)
            return
        if previous is not None and previous is not screen:
            if (previous.key[0] in ('done', 'error', 'offline') and
                    self.screens.get(previous.key) is previous):
                self.screens.pop(previous.key, None)
            if previous not in self.screens.values():
                delete_widgets(previous.root)

    def rail_destination(self, snapshots, previous, screen):
        from instant_nav import measure

        if self.toast_obj is not None or self.modal_open():
            return None, False, 'overlay'
        if self.pstate() not in ('standby', 'complete') or self.frame_pending is not None:
            return None, False, 'printer-state'
        if previous is None or previous.key not in snapshots.keys or screen is None:
            return None, False, 'cold-view'
        if self.memory_pressure or self.printmode.lean_requested() or not snapshots.allow_effect():
            return None, False, 'memory-or-lean'
        if snapshots.sync_backend() is None:
            return None, False, 'display-unavailable'
        if snapshots.transition is not None:
            return None, False, 'transition-busy'
        if any(key in PRESS_RELEASES or key in PRESSED_FILLS for key in screen.rail_buttons):
            return None, False, 'destination-pressed'

        started = time.monotonic()
        try:
            if snapshots.effect == 'cut':
                if (self.moon.busy.get('filament')
                        or snapshots.cached_destination(previous, screen, self.snapshot_stamp) is None):
                    return None, False, 'configured-cut'
                measure(self.rail_prepare_phases, 'projection', self.prepare_snapshot, screen)
                entry = snapshots.candidate(previous, screen, self.parts_changed, self.snapshot_stamp)
                return entry, True, 'configured-cut'
            deadline = started + snapshots.prepare_budget - self.rail_prepare_s
            if started >= deadline:
                return None, False, 'render-budget'
            entry = snapshots.candidate(previous, screen, self.parts_changed, self.snapshot_stamp)
            if entry is not None:
                return entry, snapshots.repair_enabled, self.rail_prepare_reason or 'cached'
            if snapshots.neon is None and snapshots.compose is None:
                return None, False, 'compositor-unavailable'
            prepare = self.prepare_rail_snapshot if snapshots.repair_enabled else self.prepare_snapshot
            entry, projected, reason = snapshots.refresh_for_tap(
                screen, prepare, self.snapshot_stamp, self.parts_changed, deadline,
                self.rail_prepare_phases)
            self.rail_prepare_reason = reason
            return entry, projected, reason
        finally:
            self.rail_prepare_s += time.monotonic() - started

    def activate_view(self, screen):
        # Finish layout before activation so the first touch has valid hit targets.
        screen.root.update_layout()
        reveal = self.finish_boot_handoff()
        if screen.key == BOOT_VIEW:
            if reveal is None or not reveal.bridge(screen.root):
                return False
            screen.root.update_layout()
        elif screen.key == VIEWS['offline'] and hasattr(screen, 'waiting_status'):
            if reveal is not None and reveal.fade_root is not None:
                reveal.cancel()
            self.mount_waiting_hero(screen, reveal)
            if reveal is not None:
                reveal.use_wait_status(screen.waiting_status)
            screen.root.update_layout()
        elif reveal is not None:
            if screen.key == BROWSE_VIEWS['home'] and self.printmode.speculative:
                hero = getattr(screen, 'hero3d', None) or getattr(self, 'hero3d', None)
                reveal.reveal(screen.root, hero, MOTION, FLICK)
            else:
                reveal.cancel()
        if self.snapshots is not None:
            self.snapshots.active = screen
        lv.screen_load(screen.root)
        self.request_update()
        if screen.key[0] == 'browse' and not math.isfinite(self.prebuild_at):
            self.prebuild_at = time.monotonic() + 2
            self.schedule_growth()
        MOTION.request_frame()
        return True

    def finish_boot_handoff(self):
        # Layout is complete. Claim the final fb0 frame before loading a KMS view.
        if self.boot_player_pending:
            frame = BootFrame.claim()
            self.boot_player_pending = False
            self.boot_reveal = BootReveal(lv, frame, HERE, widget_event, delete_widgets)
        return self.boot_reveal

    def use_view(self, screen):
        self.current = screen
        self.scr = screen.root
        self.upd = screen.upd
        self.cache = screen.cache

    @staticmethod
    def same_except_measured_temperature(old, new):
        if old is None or new is None or old.keys() != new.keys():
            return False
        for name, value in old.items():
            other = new[name]
            if value is other:
                continue
            if name in ('extruder', 'heater_bed') and isinstance(value, dict) and isinstance(other, dict):
                if value.keys() == other.keys() and all(
                        field == 'temperature' or other[field] == data for field, data in value.items()):
                    continue
            if value != other:
                return False
        return True

    def parts_changed(self, screen, *, thermals=False):
        # Most UI ticks fall between Moonraker polls. Skip structural checks
        # until a producer publishes new data. Explicit navigation always checks.
        moon = self.moon
        last = screen.last_parts
        read_ahead = self.files_thumbs.allow_read_ahead
        hero = getattr(screen, 'hero3d', None)
        lamp_changed = hero is not None and hero.ok and not hero.boot_frozen and hero.variant != bool(moon.light)
        face_pending = (hero is not None and hero.ok and hero.image is not None and not hero.boot_frozen
                        and self.first_frame_rendered and hero.display_status is None)
        return (lamp_changed or face_pending or (self.memory_budget is None and
                                 getattr(screen, 'files_read_ahead', read_ahead) != read_ahead) or
                getattr(screen, 'files_ready', self.files_thumbs.ready_revision) != self.files_thumbs.ready_revision or
                last is None or (last[0] is not self._state and
                                 not (thermals and self.same_except_measured_temperature(last[0], self._state))) or
                last[1] != self.frame_pending or
                last[2] != moon.files_ver or last[3] != moon.meta_ver or last[4] is not moon.net or
                last[5] != moon.busy.get('filament') or last[6] != moon.busy.get('move') or
                last[7] != moon.busy.get('dryer') or
                (screen.key == BROWSE_VIEWS['settings'] and last[8] != (moon.versions, moon.versions_checked)) or
                (screen.key in COMMAND_PARTS and last[9] != moon.command_version))

    def refresh_parts(self):
        moon = self.moon
        self.current.last_parts = (self._state, self.frame_pending, moon.files_ver, moon.meta_ver, moon.net,
                                   moon.busy.get('filament'), moon.busy.get('move'), moon.busy.get('dryer'),
                                   (moon.versions, moon.versions_checked), moon.command_version)
        changed = False
        for update in self.current.parts:
            changed = update() or changed
        if changed:
            self.current.snapshot_revision += 1
        return changed

    def refresh_hidden(self, now):
        if not self.first_frame_rendered or self.idle_input_pending():
            return
        previous = self.current
        key, screen = None, None
        if self.view != VIEWS['offline'] and now >= self.prebuild_at:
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
            if self.snapshots is not None and screen.key in BROWSE_TABS:
                self.refresh_labels()
            self.scr.update_layout()
            self.screens[key] = screen
        except Exception:
            log.exception('idle refresh %s failed', key[1])
            self.screens.pop(key, None)
            if screen is not None:
                delete_widgets(screen.root)
        finally:
            self.use_view(previous)
        return True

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

    def prepare_snapshot(self, screen, *, rail=False):
        previous = self.current
        if self.memory_budget is not None and screen is previous:
            return  # The onscreen root has already published its visible state.
        try:
            self.use_view(screen)
            drying = (rail and screen.key == BROWSE_VIEWS['filament']
                      and (self.dry_started or self.dryer()['on']))
            if rail and not drying and not self.moon.busy.get('filament') and not self.parts_changed(screen, thermals=True):
                screen.last_parts = (self._state, *screen.last_parts[1:])
            else:
                self.refresh_parts()
            self.refresh_labels()
        finally:
            self.use_view(previous)

    def prepare_rail_snapshot(self, screen):
        rail = self.snapshots
        entry = rail.entries.get(screen.key)
        if (entry is not None and entry.screen is screen and self.can_project_rail_labels(screen)
                and entry.stamp == self.snapshot_stamp(screen) and entry.view_key == rail.view_key(screen)):
            self.project_rail_labels(screen)
        else:
            self.prepare_snapshot(screen, rail=True)

    def can_project_rail_labels(self, screen):
        return (self.pstate() in ('standby', 'complete') and not self.in_print
                and (self.st().get('webhooks') or {}).get('state') in (None, 'ready')
                and not self.moon.busy.get('filament')
                and not (screen.key == BROWSE_VIEWS['controls'] and self.targets)
                and not (screen.key == BROWSE_VIEWS['filament'] and (self.dry_started or self.dryer()['on']))
                and not (screen.key == BROWSE_VIEWS['home'] and self.heating_step())
                and not self.parts_changed(screen, thermals=True))

    def project_rail_labels(self, screen):
        previous = self.current
        try:
            self.use_view(screen)
            for update in screen.rail_labels:
                update()
            screen.last_parts = (self._state, *screen.last_parts[1:])
        finally:
            self.use_view(previous)

    def snapshot_stamp(self, screen):
        now = time.time()
        dryer_minute = None
        if screen.key == BROWSE_VIEWS['filament'] and self.dry_started is not None:
            start, minutes = self.dry_started
            dryer_minute = max(0, int((start + minutes * 60 - now) // 60))
        return bool(self.moon.light), dryer_minute

    def thumbnail_changing(self, widget):
        root = lv._lvgl.lv_obj_get_screen(widget._pointer)
        for screen in self.screens.values():
            if screen.root._pointer == root:
                if self.snapshots is not None:
                    self.snapshots.widget_changing(screen, widget)
                screen.snapshot_revision += 1
                break
        return root == lv.screen_active()._pointer

    def thumbnail_frame_presented(self, page, timestamp):
        rail = self.snapshots
        if rail is not None and self.view == BROWSE_VIEWS['files']:
            rail.complete_files_capture(page, self.files_capture_blocked)
        if _thumb_cache.trace is not None:
            _thumb_cache.trace.complete(page, timestamp)
        entries = self.files_flip_receipts.pop(page, None)
        if (entries is not None and self.view == BROWSE_VIEWS['files'] and
                self.files_thumbs.presented(entries)):
            self.request_update()

    def files_capture_blocked(self):
        # A touch can already be readable when the loop consumes this DRM flip.
        return (self.memory_pressure or self.printmode.lean_requested()
                or self.touching() or self.idle_input_pending())

    def note_flush(self, _event):
        self.last_flush_at = time.monotonic()
        files = getattr(self, 'files_thumbs', None)
        on_files = self.view == BROWSE_VIEWS['files']
        rail = self.snapshots if on_files else None
        entries = files.drawn if files is not None and on_files else None
        trace = _thumb_cache.trace if _thumb_cache is not None else None
        if not (entries or trace or rail) or not lv._lvgl.lv_display_flush_is_last(self.disp._pointer):
            return
        pipeline = self.display_pipeline
        if pipeline is not None and pipeline._paused:
            return
        scanout = pipeline.scanout if pipeline is not None else None
        if trace is not None:
            trace.flush(scanout)
        if scanout is not self.files_flip_backend:
            self.files_flip_backend = scanout
            self.files_flip_receipts.clear()
        if scanout is None:
            if entries is not None and files.presented(entries):
                self.request_update()
        else:
            page = scanout._prepared or scanout._pending
            if page is not None:
                if entries is not None:
                    self.files_flip_receipts[page] = entries
                capture = (rail is not None and not (self.touching() or MOTION.tracks or self.surfaces.copies
                        or PRESSED_FILLS or PRESS_RELEASES or self.toast_obj is not None or self.modal_open()
                        or self.memory_pressure or self.printmode.lean_requested())
                        and rail.stage_files_capture(self.current, scanout, page, self.snapshot_stamp))
                if entries is not None or trace is not None or capture:
                    scanout.frame_observer = self.thumbnail_frame_presented

    def idle_work_deadline(self):
        pipeline = self.display_pipeline
        scanout = pipeline.scanout if pipeline is not None else None
        frame_at = max(self.last_flush_at, getattr(scanout, 'last_scanout_at', 0.0))
        return max(self.last_touch + IDLE_TOUCH_GAP, frame_at + IDLE_FRAME_GAP, self.idle_work_again)

    def idle_input_pending(self):
        reports = getattr(self.pointer, 'reports', None)
        if reports is not None and reports.queue:
            return True
        fd = getattr(self.pointer, 'fd', None)
        return fd is not None and bool(select_fds([fd], [], [], 0)[0])

    def run_idle_work(self, now, capture):
        if (self.printmode.lean_requested(now) or self.memory_pressure or not self.first_frame_rendered
                or self.touching() or MOTION.tracks or self.toast_obj is not None
                or now < self.idle_work_deadline()
                or (self.current.snapshot_busy is not None and self.current.snapshot_busy())):
            return
        pipeline = self.display_pipeline
        if pipeline is not None and pipeline.scanout is not None and pipeline.scanout.busy:
            return
        self.idle_input_ready = self.idle_input_pending()
        if self.idle_input_ready:
            return
        # Finish building the retained roots first. After that, capture can
        # prepare a dirty root itself. Run at most one job before yielding.
        if (not capture or self.prebuild_views or not self.capture_idle_snapshot(now)):
            if not self.refresh_hidden(now):
                return
        self.idle_work_again = time.monotonic() + IDLE_WORK_GAP
        self.idle_input_ready = self.idle_input_pending()

    def capture_idle_snapshot(self, now, *, missing_only=False, only=None):
        budget = self.memory_budget
        if self.memory_pressure or self.surfaces.copies:
            return
        pipeline = self.display_pipeline
        if (self.printmode.lean_requested(now) or not self.snapshots_enabled
                or self.boot_player_pending or not self.first_frame_rendered
                or (self.boot_reveal is not None and self.boot_reveal.buffer is not None)
                or pipeline is None or pipeline.scanout is None):
            return
        if self.snapshots is None:
            try:
                from pathlib import Path
                from instant_nav import RailSnapshots

                self.snapshots = RailSnapshots(lv, self.disp, pipeline, Path(HERE), BROWSE_TABS,
                                               widget_event, lambda: self.kms_loop_running,
                                               animate=getattr(self.pointer, 'monotonic_reports', False))
            except (AttributeError, ImportError, OSError, ValueError) as error:
                self.snapshots_enabled = False
                log.warning('Using normal rail navigation: %s', error)
                return
            self.snapshots.active = self.current
            self.snapshots.allow_effect = lambda: self.printmode.speculative
            if budget is not None:
                register_rail_cache(self)
        if budget is not None:
            pipeline.scanout.snapshot_min_kib = GROW_KIB
        if budget is None:
            return self.snapshots.capture_one(self.screens, now, self.prepare_snapshot, self.snapshot_stamp,
                                              self.idle_input_pending)
        screens = self.screens if only is None else {only.key: only}
        return self.snapshots.capture_one(screens, now, self.prepare_snapshot, self.snapshot_stamp,
                                          self.idle_input_pending, budget.can_grow, missing_only)

    def rail_cache_ready(self):
        pipeline, rail = self.display_pipeline, self.snapshots
        if pipeline is None or pipeline.scanout is None or not self.snapshots_enabled:
            return True
        # Continue filling the other caches if CMA rejects an allocation.
        return rail is not None and (len(rail.entries) == SNAPSHOT_LIMIT or rail.retry_at > time.monotonic())

    def growth_input_idle(self):
        return not self.finger and time.monotonic() >= self.last_touch + IDLE_TOUCH_GAP

    def growth_metadata_allowed(self):
        idle = (self.files_thumbs.visible_prefetch_ready() if self.view == BROWSE_VIEWS['files']
                else self.growth_input_idle())
        return (idle and not self.files_cache_lean and not self.memory_budget.level
                and self.memory_budget.growth_blocked_at is None)

    def files_growth_allowed(self):
        return self.growth_pending and self.growth_metadata_allowed() and self.growth_files_page is not None

    def prefetched_metadata_visible(self, path):
        return self.view == BROWSE_VIEWS['files'] and path in self.visible_file_paths

    def notify_prefetched_metadata(self, published):
        if published and self.view == BROWSE_VIEWS['files']:
            self.ui_wake.notify(FILES_SOURCES_CHANGED)
            return
        if self.growth_pending:
            self.ui_wake.notify(GROWTH_READY)
        elif published:
            self.ui_wake.notify(GROWTH_INVALIDATED)

    def schedule_growth(self, delay=0):
        if not self.growth_pending:
            return
        if self.prebuild_views and not math.isfinite(self.prebuild_at):
            # Browse activation sets the first deadline and resumes this timer.
            self.growth_timer.pause()
            return
        now = time.monotonic()
        deadline = max(now + delay, self.last_touch + IDLE_TOUCH_GAP,
                       self.idle_work_again, self.prebuild_at if self.prebuild_views else 0)
        self.growth_timer.set_period(max(1, math.ceil((deadline - now) * 1000)))
        self.growth_timer.reset()
        self.growth_timer.resume()

    def rearm_growth(self):
        if self.memory_budget.level or self.printmode.lean_requested():
            return
        self.memory_budget.growth_blocked_at = None
        self.growth_pending = True
        self.growth_previews = None
        self.growth_files_ready = False
        self.growth_rail_remaining = len(BROWSE_TABS)
        self.growth_rail_retry = 8
        self.schedule_growth()

    def check_growth_signals(self):
        from rich_tints import loaded_colours

        signals = (self.view, self.files_page, self.sort, self.moon.files_ver, self.moon.light,
                   loaded_colours(self.st().get('mmu')), self.files_cache_lean, self.dimmed, self.modal_open())
        if signals != self.growth_signals:
            self.growth_signals = signals
            self.rearm_growth()

    def service_pressure(self, timer):
        timer.pause()
        budget = self.memory_budget
        was_pressure = self.memory_pressure
        self.memory_pressure = bool(budget.level)
        if not self.memory_pressure and self.glyph_warmup.recover():
            self.request_update()
        if self.memory_pressure or (budget.previous is not None and budget.previous[1] < TINT_CANCEL_KIB):
            home = self.screens.get(BROWSE_VIEWS['home'])
            if (hero := getattr(home, 'hero3d', None)) is not None:
                hero.stop_tint()
        self.set_files_cache_lean(self.printmode.lean_requested())
        if self.memory_pressure:
            self.files_thumbs.pump()
            if self.service_memory_budget(self.touching()) is False:
                timer.reset()
                timer.resume()
        elif (was_pressure or (budget.growth_blocked_at is not None and budget.previous is not None
                              and budget.previous[1] > budget.growth_blocked_at + REARM_KIB)):
            self.rearm_growth()

    def service_growth(self, timer):
        timer.pause()
        budget = self.memory_budget
        if not self.growth_pending or self.dimmed or self.modal_open() or self._wake_pending:
            return
        if budget.level or self.printmode.lean_requested() or budget.growth_blocked_at is not None:
            self.growth_pending = False
            return
        now = time.monotonic()
        pipeline = self.display_pipeline
        scanout = pipeline.scanout if pipeline is not None else None
        if (self.touching() or self.idle_input_pending() or not self.first_frame_rendered or
                MOTION.tracks or (scanout is not None and scanout.busy) or
                (self.snapshots is not None and self.snapshots.transition is not None)):
            self.schedule_growth(.2)
            return
        if now < max(self.last_touch + IDLE_TOUCH_GAP, self.idle_work_again,
                     self.prebuild_at if self.prebuild_views else 0):
            self.schedule_growth()
            return
        if self.view[0] != 'browse':
            self.growth_pending = False
            return
        if _thumb_cache.decode_active():
            return
        if self.tint_child_running():
            self.schedule_growth(.25)
            return
        from ace_widget import warm_ace

        if warm_ace(self, BROWSE_VIEWS['filament'], now):
            self.idle_work_again = now + IDLE_WORK_GAP
            self.schedule_growth()
            return
        self._state = self.st()
        try:
            if self.prebuild_views and self.refresh_hidden(now):
                self.idle_work_again = time.monotonic() + IDLE_WORK_GAP
                self.schedule_growth()
                return
            rail_ready = self.rail_cache_ready()
            if not rail_ready or self.growth_rail_remaining:
                if self.capture_idle_snapshot(now, missing_only=not rail_ready):
                    if rail_ready:
                        self.growth_rail_remaining -= 1
                    self.idle_work_again = time.monotonic() + IDLE_WORK_GAP
                    self.schedule_growth()
                    return
                self.growth_rail_remaining = 0
            if budget.growth_blocked_at is not None:
                self.growth_pending = False
                return
            if not self.rail_cache_ready() and self.growth_rail_retry:
                self.growth_rail_retry -= 1
                self.schedule_growth(.25)
                return
            shown = self.view == BROWSE_VIEWS['files']
            if not self.growth_files_ready:
                self.growth_files_page = self.files_page
                rows, _ = self.request_files_window(shown=shown, growth=True)
                if not self.moon.prefetch_settled(rows):
                    return
                self.files_thumbs.pump_growth()
                if not self.files_thumbs.rich_window_ready():
                    if self.files_thumbs._pending is None:
                        delay = self.files_thumbs.retry_deadline() - time.monotonic()
                        if math.isfinite(delay):
                            self.schedule_growth(max(.01, delay))
                        else:
                            self.growth_pending = False
                    return
                self.growth_files_ready = True
                files = self.screens.get(BROWSE_VIEWS['files'])
                if (files is not None and files is not self.current and
                        getattr(files, 'files_ready', None) != self.files_thumbs.ready_revision):
                    self.prepare_snapshot(files)
                    if self.capture_idle_snapshot(now, only=files):
                        self.idle_work_again = time.monotonic() + IDLE_WORK_GAP
                        self.schedule_growth()
                        return
            if _thumb_cache.decode_active():
                return
            self.warm_rich_previews()
        finally:
            self._state = None

    def memory_trim_busy(self):
        scanout = self.display_pipeline.scanout if self.display_pipeline is not None else None
        return (_thumb_cache.decode_active() or self.idle_input_pending() or
                bool(MOTION.tracks) or (scanout is not None and scanout.busy))

    def service_memory_budget(self, finger):
        if self.memory_budget is None:
            return
        level = self.memory_budget.level
        settled_print = self.printmode.lean and self.view is not None and self.view[0] == 'print'
        cache_lean = self.printmode.lean_requested()
        if not cache_lean:
            self.lean_cache_shed = False
        if not level:
            self.glyph_warmup.recover()
            if not cache_lean:
                return
        if finger or self.modal_open():
            return False
        pipeline = self.display_pipeline
        if (pipeline is not None and pipeline.scanout is not None and pipeline.scanout.busy or
                self.snapshots is not None and self.snapshots.transition is not None):
            return False
        retired = False
        if settled_print or (cache_lean and not self.printmode.lean):
            for key, screen in tuple(self.screens.items()):
                if screen is self.current:
                    continue
                if self.snapshots is not None and (entry := self.snapshots.entries.get(key)) is not None:
                    entry.screen = None
                del self.screens[key]
                delete_widgets(screen.root)
                if (hero := getattr(screen, 'hero3d', None)) is not None:
                    hero.release_frames()
                retired = True
                if key in BROWSE_TABS and key not in self.prebuild_views:
                    self.prebuild_views.append(key)
        if retired:
            # Deleting views can unpin previews after the first LEAN shed.
            self.lean_cache_shed = False
        caches_ready, reclaimed = self.memory_budget.shed_caches(LEAN_SHED if cache_lean else level)
        self.lean_cache_shed = cache_lean and caches_ready
        if reclaimed or retired:
            self.heap_trim.request(after_shed=True)
        return caches_ready

    def view_failed(self, view, failed, previous):
        if self.boot_reveal is not None:
            self.boot_reveal.cancel()
        if self.snapshots is not None:
            self.snapshots.active = None
            if self.snapshots.pipelined_active:
                self.snapshots.cancel()
            else:
                self.snapshots.transition = None
                self.display_pipeline.resume_flushes()
        log.error('render %s failed:\n%s', view[1], traceback.format_exc())
        now = time.monotonic()
        self.fails = [t for t in self.fails if now - t < 60] + [now]
        if len(self.fails) > 20:
            log.error('screen keeps failing to draw; exiting so the supervisor restarts us')
            self.hard_exit(1)
        if self.failed_view != view:
            self.failed_view, self.view_failure_count = view, 0
        self.view_failure_count += 1
        self.retry_at = now + 3 if self.view_failure_count < 3 else float('inf')
        self.close_overlay()
        self.surfaces.clear_exit()
        self.surfaces.clear_copies()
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
        self.activate_view(self.current)
        if failed is not None:
            delete_widgets(failed.root)
        if previous is not None and previous is not failed and previous not in self.screens.values():
            delete_widgets(previous.root)

    def scr_fallback(self, name):
        self.topbar(FX, full=True, overline='SCREEN ERROR', overline_color=WARN)
        title = wrap(self.scr, 'This screen couldn’t load', FX, BODY_Y, 'headline', TX, FW, 2)
        y = BODY_Y + title.get_height() + M
        card = box(self.scr, FX, y, FW, 1, r=R_CARD, border=S2, bw=HAIR)
        inset = PAD - HAIR
        body = wrap(card, 'Your printer and any print keep running.', inset, inset, 'body', TX2, FW - 2 * PAD, 2)
        log_path = '…/' + '/'.join(APP_LOG.split('/')[-2:])
        detail_y = body.get_y() + body.get_height() + G
        log_label = text(card, log_path, inset, detail_y, 'caption', TX3)
        log_label.update_layout()
        card.set_height(detail_y + log_label.get_height() + PAD + HAIR)
        button(self.scr, FX, ACT_Y, 376, ACT_H, 'Home', 'pri', 'home',
               cb=lambda: (setattr(self, 'browse', True), setattr(self, 'tab', 'home'), self.render()))
        button(self.scr, FX + 376 + G, ACT_Y, FW - 376 - G, ACT_H, 'Restart screen', 'n', 'restart', cb=lambda: self.hard_exit(3))

    def tick(self):
        if (self.display_pipeline is not None and not self._wake_pending
                and not self.touching() and not self.modal_open()):
            self.display_pipeline.retry()
        self._state = self.st()
        try:
            now = time.monotonic()
            self.update_screen(now)
            if not self.idle_input_ready:
                _thumb_cache.resume_ready()
                self.files_thumbs.pump()
            self.update_deadline = self.next_update(now)
        finally:
            self._state = None

    def request_update(self):
        self.update_deadline = 0.0
        self.update_timer.ready()

    def handle_wake(self, events=None):
        if events is None:
            events = self.ui_wake.drain()
        if STOCK_PAUSED in events:
            # A retained stock screen may have drawn before it was re-paused.
            self.scr.invalidate()
            lv.layer_top().invalidate()
            MOTION.request_frame()
        if FILES_SOURCES_CHANGED in events:
            if self.view == BROWSE_VIEWS['files']:
                self.request_files_window(shown=True, growth=True)
            events = events.replace(FILES_SOURCES_CHANGED, b'')
        if self.memory_budget is not None:
            if MEMORY_CHANGED in events:
                self.service_pressure(self.pressure_timer)
            if GROWTH_INVALIDATED in events:
                self.rearm_growth()
            if GROWTH_READY in events:
                _thumb_cache.resume_ready()
                self.files_thumbs.pump()
                self.schedule_growth()
                if (self.view == BROWSE_VIEWS['files'] and
                        self.files_thumbs.retry_deadline() < self.update_deadline):
                    self.request_update()
            events = events.translate(None, GROWTH_READY + GROWTH_INVALIDATED + MEMORY_CHANGED)
        if events.strip(LIVE_STATUS):
            self.request_update()
        elif events and not self.dimmed:
            # Keep an earlier deadline so a stream cannot postpone the frame.
            now = time.monotonic()
            delay = FRAME_MS
            if self.printmode.lean:
                delay = max(delay, math.ceil((self.printmode.live_at - now) * 1000))
            live_due = now + delay / 1000
            if live_due < self.update_deadline:
                self.update_deadline = live_due
                self.update_timer.set_period(delay)
                self.update_timer.reset()

    def update_due(self, timer):
        # Also supply a slow retry if an unexpected exception escapes tick().
        self.update_deadline = time.monotonic() + 5
        try:
            self.tick()
        finally:
            timer.set_period(max(1, math.ceil((self.update_deadline - time.monotonic()) * 1000)))
            timer.reset()

    def next_update(self, now):
        # Bound the fallback interval even if no state or animation is due.
        deadline = now + 60
        offline = self.initial_status_deadline if self.view == BOOT_VIEW else self.offline_deadline()
        if offline is not None and now < offline:
            deadline = min(deadline, offline)
        finger = self.touching()
        modal = self.modal_open()
        wall = time.time()
        if self.view == VIEWS['offline']:
            for since, seconds in ((self.moon.offline_since, 45), (self.startup_since, 90)):
                if since is not None and now < since + seconds:
                    deadline = min(deadline, since + seconds)
        elif not self.dimmed and not modal and not self._state.get('stale'):
            deadline = min(deadline, now + 60 - wall % 60)
            if self.view[0] == 'done' or (self.view[0] in ('browse', 'print') and self.printing()):
                # Raw telemetry can change without a wake when its rounded value stays the same.
                deadline = min(deadline, now + 5)
        if self.pending is not None:
            p = self.pending
            due = p['t'] + (100 if p['kind'] == 'start' else 40)
            if now < due:
                deadline = min(deadline, due)
        if now < self.moon.priority_until < deadline:
            deadline = self.moon.priority_until
        if now < (light_deadline := self.moon.light_deadline) < deadline:
            deadline = light_deadline
        for target, command in self.targets.values():
            if (target > 0 or self.view == BROWSE_VIEWS['controls']) and now < command.started + 4 < deadline:
                deadline = command.started + 4
        if not finger:
            if (not self.dimmed and not self._wake_pending and not getattr(self.pointer, 'physical_down', False)
                    and self.view[0] in ('browse', 'print', 'done')):
                deadline = min(deadline, self.last_touch + DIM_AFTER)
            if not self.toast_modal and self.toast_key is not None and now < self.toast_key[1] + BANNER_SECONDS:
                deadline = min(deadline, self.toast_key[1] + BANNER_SECONDS)
            if not modal:
                if self.display_pipeline is not None:
                    retry = self.display_pipeline.retry_deadline
                    if retry is not None:
                        deadline = min(deadline, retry)
                if now < self.retry_at < deadline:
                    deadline = self.retry_at
                if (self.memory_budget is None and not self.printmode.lean_requested(now)
                        and not self.memory_pressure and not self.dimmed
                        and self.current is self.screens.get(self.view) and self.frame_pending is None
                        and self.prebuild_views and self.view != VIEWS['offline']):
                    deadline = min(deadline, max(now + IDLE_WORK_GAP, self.idle_work_deadline(), self.prebuild_at))
        if not finger and not modal and not self.dimmed and not self._wake_pending:
            if self.memory_budget is None or self.view == BROWSE_VIEWS['files']:
                deadline = min(deadline, self.files_thumbs.retry_deadline())
            deadline = min(deadline, self.glyph_warmup_at(now))
            idle_at = self.idle_work_deadline()
            if self.memory_budget is None and not self.printmode.lean_requested(now) and now < idle_at:
                deadline = min(deadline, idle_at)
            screen = self.screens.get(self.view)
            if screen is not None and screen is self.current and screen.wake_deadline is not None:
                wake_at = screen.wake_deadline()
                if wake_at is not None and now < wake_at:
                    deadline = min(deadline, wake_at)
        if self.view == BROWSE_VIEWS['filament'] and self.dry_started and not modal and not self.dimmed:
            started, minutes = self.dry_started
            if (left := started + minutes * 60 - wall) > 0:
                dryer = self.dryer()
                if dryer['on'] and not dryer['left']:
                    deadline = min(deadline, now + left % 60 + .001)
        return min(deadline, self.printmode.deadline(now, busy=finger or modal or self.dimmed))

    def glyph_warmup_at(self, now):
        budget = self.memory_budget
        if (self.glyph_warmup.jobs is None or not self.first_frame_rendered or self.boot_player_pending
                or self.memory_pressure or (budget is not None and budget.level)
                or self.frame_pending is not None or self.view not in BROWSE_TABS
                or self.current is not self.screens.get(self.view)
                or self.printmode.lean_requested(now)):
            return math.inf
        if budget is not None and (budget.previous is None or budget.previous[1] < GROW_KIB + GROW_MARGIN_KIB):
            return math.inf
        return max(self.glyph_warmup.next_at, self.last_touch + IDLE_TOUCH_GAP)

    def update_priority(self, *, command_pending=False):
        now = time.monotonic()
        locally_active = (command_pending or (self.pending or {}).get('kind') == 'start'
                          or self.moon.priority_busy
                          or any(self.moon.busy.get(tag) for tag in ('move', 'mmu', 'filament'))
                          or any(target > 0 and now < command.started + 4 for target, command in self.targets.values()))
        activity = activity_mode(self.st(), locally_active)
        mode = self.printmode
        mode.observe(activity, now, memory_event_at=self.moon.memory_event_at)
        self.ui_priority.set_mode(activity)
        home = self.screens.get(BROWSE_VIEWS['home'])
        hero = getattr(home, 'hero3d', None)
        budget = self.memory_budget
        tint_pressure = budget is not None and budget.previous is not None and budget.previous[1] < TINT_CANCEL_KIB
        if hero is not None and (mode.lean_requested(now) or self.memory_pressure or tint_pressure):
            hero.stop_tint()
        if mode.lean_requested(now):
            self.set_files_cache_lean(True)
        self.service_printmode(now, hero)
        if not mode.lean_requested(now):
            self.set_files_cache_lean(False)

    def set_files_cache_lean(self, lean):
        if self.memory_budget is not None:
            lean = lean or self.memory_pressure
        if self.files_cache_lean != lean:
            self.files_cache_lean = lean
            if self.memory_budget is not None and lean:
                self.growth_files_page = None
                self.growth_pending = False
                self.memory_budget.growth_blocked_at = None
                self.growth_timer.pause()
            self.files_thumbs.set_lean(lean, shed_now=self.memory_budget is None)
            self.moon.prefetch_file_metadata(())
            if self.view == BROWSE_VIEWS['files']:
                self.request_files_window(shown=True)

    def service_printmode(self, now, hero):
        mode = self.printmode
        target = mode.target(now)
        if target == mode.lean and not mode.shed_pending:
            return
        if (self.touching() or MOTION.tracks or self.idle_input_pending() or
                (self.snapshots is not None and self.snapshots.transition is not None)):
            return
        if target != mode.lean:
            mode.switch(target)
            if hero is not None:
                if target:
                    hero.suspend()
                    if self.memory_budget is None:
                        hero.shed_frames()
                else:
                    hero.resume()
        if not mode.shed_pending:
            return
        pipeline = self.display_pipeline
        scanout = pipeline.scanout if pipeline is not None else None
        if self.modal_open() or (scanout is not None and scanout.busy):
            return
        if self.memory_budget is None:
            if self.snapshots is not None and not self.snapshots.shed_snapshots():
                return
            _thumb_cache.shed_unpinned()
            if (files := self.screens.get(BROWSE_VIEWS['files'])) is not None:
                self.clear_files_preview(files)
        self.heap_trim.request(after_shed=True)
        mode.shed_pending = False

    def update_screen(self, now):
        finger = self.touching()
        if self.memory_budget is None and not finger and now >= self.memory_check_at:
            self.memory_check_at = now + 1
            threshold = MEMORY_RECOVER_KIB if self.memory_pressure else MEMORY_SHED_KIB
            self.memory_pressure = available_kib() < threshold
            if self.memory_pressure:
                home = self.screens.get(BROWSE_VIEWS['home'])
                if (hero := getattr(home, 'hero3d', None)) is not None:
                    hero.shed_frames()
                _thumb_cache.shed_unpinned()
                if not MOTION.tracks and (files := self.screens.get(BROWSE_VIEWS['files'])) is not None:
                    self.clear_files_preview(files)
                if self.glyph_warmup.shed():
                    self.heap_trim.request(after_shed=True)
                if self.snapshots is not None:
                    self.snapshots.shed_snapshots()
            else:
                self.glyph_warmup.recover()
        self.moon.set_touching(finger)
        want = self.desired_view()
        pk = self.frame_pending = self.pending_kind()
        self.update_priority()
        self.service_memory_budget(finger)
        if self.dry_command is not None and self.dry_command.finished:
            if not self.dry_command.failed:
                self.dry_started = (time.time(), 240) if self.dry_command.value else None
            self.dry_command = None
        state = self.pstate()
        runout = state == 'paused' and paused_runout(self.st())[0]
        notice = self.moon.notice
        attention = want[0], state, runout, notice[2] if notice is not None and notice[1] else None
        previous = self.attn
        attention_changed = previous != attention
        if attention_changed:
            if self.dimmed and previous is not None and (
                    previous[:2] != attention[:2] or runout or attention[3] is not None):
                self.wake()
            self.attn = attention
        retry = self.current is not self.screens.get(want) and now >= self.retry_at
        finishing_effect = (self.snapshots is not None and self.snapshots.transition is not None
                            and self.printmode.target(now) != self.printmode.lean)
        switching = (not finger and not finishing_effect
                     and (want != self.view or (not self.modal_open() and (retry or self.render_pending))))
        if switching:
            self.render(want)
            if self.memory_budget is not None and self.printmode.lean_requested():
                self.service_memory_budget(False)
        elif want == self.view and self.current is self.screens.get(want):
            if self.modal_open():
                if not finger:
                    self.refresh_overlay()
            elif not self.dimmed and self.printmode.allow_live(
                    now, immediate=self._wake_pending or attention_changed or pk != self.last_live_pending or
                    self.last_live_commands != self.moon.command_version or
                    (self.cache.get('tb_l', (None, False))[1] and not self.moon.light_status(now)[1])):
                self.last_live_pending = pk
                if not finger:
                    self.last_live_commands = self.moon.command_version
                # The offline timeout can elapse without a new state snapshot.
                if not finger and (self.parts_changed(self.current) or want == VIEWS['offline']):
                    try:
                        self.refresh_parts()
                    except Exception:
                        self.view_failed(self.view, self.current, self.current)
                self.refresh_labels()
        if not finger:
            self.toast_tick(now, pk)
            if (not self.dimmed and not self._wake_pending and not self.modal_open() and not switching and pk is None
                    and self.current is self.screens.get(want)):
                capture = self.snapshots_enabled and want in BROWSE_TABS
                if self.memory_budget is None:
                    self.run_idle_work(time.monotonic(), capture)
                if self.idle_input_ready:
                    return
                if want == BROWSE_VIEWS['files']:
                    warm_preview(self, self.current)
                if HOTPATH_TUNING and self.printmode.speculative:
                    self.collect_idle_garbage(now)
                if now >= self.glyph_warmup_at(now):
                    scanout = getattr(self.display_pipeline, 'scanout', None)
                    if (MOTION.tracks or self.idle_input_pending() or getattr(scanout, 'busy', False)
                            or (self.snapshots is not None and self.snapshots.transition is not None)):
                        self.glyph_warmup.next_at = now + .2
                    else:
                        self.glyph_warmup.step()
        if (self.memory_budget is None and not finger and not self.dimmed and not self._wake_pending
                and not self.modal_open() and want != BROWSE_VIEWS['files']):
            if not self.files_cache_lean and want[0] == 'browse':
                self.request_files_window(shown=False)
            elif self.files_cache_lean:
                self.moon.prefetch_file_metadata(())
                self.files_thumbs.request({}, 0)
        if self.memory_budget is not None:
            self.check_growth_signals()
        if (not self.dimmed and not self._wake_pending and not finger
                and not getattr(self.pointer, 'physical_down', False)
                and now >= self.last_touch + DIM_AFTER and want[0] in ('browse', 'print', 'done')):
            self.dim()

    def collect_idle_garbage(self, now):
        if now - self.last_touch < GC_STARTUP_IDLE_S:
            return
        if self.gc_startup_pending and not self.prebuild_views:
            # Clean the startup objects without revisiting the oldest generation
            # while input is active. Later allocations still get automatic GC.
            gc.collect(1)
            gc.freeze()
            self.gc_startup_pending = False
        elif gc.get_count()[0] >= GC_IDLE_THRESHOLD:
            gc.collect(0)

    # ---------------------------------------------------------------- toast (results of commands)
    def toast_tick(self, now, pk):
        """Show command results in the top bar or a modal error card."""
        if self.touching():
            return
        n = self.moon.notice
        if self.error_context is not None:
            origin, kind, job, shown = self.error_context
            if (origin != self.view or (kind == 'start' and
                    (self.pstate() in ACTIVE or (job and self.start_file and job != self.start_file)))):
                self.hide_toast()
                if n is shown:
                    self.moon.notice = None
                    n = None
        short_error = n[5] if n is not None and len(n) > 5 else None
        if short_error and len(n) > 7 and n[7]:
            raw = n[0].partition(': ')[2]
            if error_copy(raw, None, None)[0] is not None:
                short_error = None
        if self.toast_modal or (self.overlay is not None and not short_error):
            return
        key, msg, err = None, None, False
        if n is not None and ((n[1] and short_error is None) or now - n[2] < BANNER_SECONDS):
            key, msg, err = ('n', n[2]), short_error or n[0], n[1]
        elif (pk == 'start' and self.view not in (BROWSE_VIEWS['home'], BROWSE_VIEWS['start'])
              and now - self.pending['t'] < BANNER_SECONDS):
            key, msg = ('p', self.pending['t']), 'Starting %s' % short_name(self.started_file or '')
        if key != self.toast_key:
            self.hide_toast()
            self.toast_key = key
            if msg and err and short_error is None:
                settle_presses()
                self.error_context = (self.view, n[3] if len(n) > 3 else None,
                                      n[4] if len(n) > 4 else None, n)
                self.toast_obj = self.error_card(msg)
                self.toast_modal = True
                if (hero := self.active_home_hero()) is not None:
                    hero.suspend()
            elif msg:
                browse = self.view[0] == 'browse'
                x = (248 if self.view[1] == 'start' else 120) if browse else 152
                if self.view == BROWSE_VIEWS['filament'] and paused_runout(self.st())[0]:
                    x = 352  # Leave Back to print available after the replacement spool loads.
                w = 644 - x  # Leave 16 px before the Light pill.
                holder = box(lv.layer_top(), x, 0, w, 64)
                t = box(holder, 0, 0, w, TOP_H, bg=BAD_S if err else S3, r=R_CTL)
                l = wrap(t, msg, 44, 0, 'label', TX, w - 56, 2)
                height = 60 if l.get_height() > lh('label') else TOP_H
                t.set_height(height)
                t.set_y((64 - height) // 2)
                icon(t, IC['warn'] if err else IC['info'], 12, (height - IC_S) // 2, IC_S, BAD if err else TX2)
                l.align(lv.ALIGN.LEFT_MID, 44, 0)
                tap(t, self.dismiss_toast, mix(BAD_S, BG, .22) if err else mix(S3, TX, .12), ext=8)
                self.toast_obj = holder
                self.surfaces.enter(holder, 'banner')
            MOTION.request_frame()

    def error_card(self, msg):
        """Map the logged command error to owner-facing guidance."""
        msg = msg.replace("'", '’')
        if ' didn’t work: ' in msg:
            title, raw = msg.split(': ', 1)
            title, body = error_copy(raw, title, 'Check the printer’s status before trying this action again.',
                                     jog=title == 'Move didn’t work')
        else:
            title, _, body = msg.partition('. ')
        precondition = title == 'Home the printer first'
        if precondition and self.view == ('browse', 'controls') and self.ctl_tab == 'move':
            body = 'Tap Home all, then try the move again.'
        t = box(lv.layer_top(), 0, 0, W, H, bg=BG, opa=SCRIM_OPA)
        cw = 560
        c = box(t, (W - cw) // 2, 0, cw, 200, bg=S if precondition else BAD_S, r=R_DLG,
                border=S2 if precondition else BAD, bw=HAIR)
        icon(c, 'info' if precondition else 'warn', 24, 24, IC_L, TX2 if precondition else BAD)
        tl = wrap(c, title, 24 + IC_L + 12, 20, 'headline', TX, cw - 48 - IC_L - 12, 2)
        y = max(24 + IC_L, tl.get_y() + tl.get_height()) + 12
        if body:
            bl = wrap(c, body, 24, y, 'body', TX2, cw - 48, 3)
            y = bl.get_y() + bl.get_height()
        button(c, 24, y + 16, cw - 48, 64, 'OK', 'pri', cb=self.dismiss_toast)
        ch = y + 16 + 64 + 24
        c.set_height(ch)
        c.set_y((H - ch) // 2)
        c.add_flag(lv.OBJ_FLAG.CLICKABLE)
        tap(t, self.dismiss_toast, mix(BG, TX, .10))
        self.surfaces.enter(c, 'dialog')
        return t

    def modal_open(self):
        return self.overlay is not None or self.toast_modal

    def hide_toast(self, *, immediate=False):
        t = self.toast_obj
        if t is None:
            return
        self.toast_obj = None
        self.toast_modal = False
        self.error_context = None
        self.request_update()
        if immediate:
            delete_widgets(t)
        else:
            self.surfaces.exit(t)
        MOTION.request_frame()

    def dismiss_toast(self):
        self.render_pending |= self.toast_modal
        self.hide_toast()
        self.moon.notice = None

    # ---------------------------------------------------------------- Anycubic's UI stays paused
    def keep_stock_paused(self):
        from stock_watch import StockWatch

        self.stock_watch = StockWatch(HERE, lambda: self.ui_wake.notify(STOCK_PAUSED))
        self.stock_watch.start()

    def snapshot_widget_changing(self, widget):
        if self.snapshots is not None:
            self.snapshots.widget_changing(self.current, widget)
        self.current.snapshot_revision += 1

    def setx(self, key, label, value):
        """set_text only when changed (keeps redraws partial)."""
        if self.cache.get(key) != value:
            self.snapshot_widget_changing(label)
            label.set_text(value)
            self.cache[key] = value

    def set_formatted(self, key, label, value, template):
        if self.cache.get(key) != value:
            self.snapshot_widget_changing(label)
            label.set_text(template % value)
            self.cache[key] = value

    def meta(self, path):
        return self.moon.meta(path) if path else {}

    # ---------------------------------------------------------------- shared chrome
    def rail(self):
        """Navigation uses a surface step and white text for the selected item."""
        items = [('home', 'home', 'Home'), ('filament', 'spool', 'Filament'), ('files', 'folder', 'Files'),
                 ('controls', 'controls', 'Controls'), ('settings', 'settings', 'Settings')]
        name = self.current.key[1]
        self.current.rail_buttons = buttons = []
        for i, (k, ic, lab) in enumerate(items):
            y = 8 + i * 80 if k != 'settings' else H - 8 - 72
            on = name == k or (k == 'files' and name == 'start')
            it = box(self.scr, 8, y, 88, 72, bg=S3 if on else None, r=R_CARD)
            c = TX if on else TX3
            icon(it, ic, (88 - IC_L) // 2, 9, IC_L, c)
            text(it, lab, 0, 9 + IC_L + 4, 'label', c, width=88, align='center')
            tap(it, (lambda k=k: self.nav(k, rail=True)), S2)
            widget_event(it, lambda e, key=BROWSE_VIEWS[k]: self.note_rail_press(e, key), lv.EVENT_CODE.PRESSED)
            for code in (lv.EVENT_CODE.PRESS_LOST, lv.EVENT_CODE.INDEV_RESET):
                widget_event(it, self.lose_rail_press, code)
            buttons.append(it._pointer)

    def topbar(self, x0, title=None, left=None, full=False, offline=False, parent=None, overline=None, overline_color=TX3):
        """Top bar row (y 8..56): [left pill | title] ... nozzle · bed · clock · Light pill."""
        parent = parent if parent is not None else self.scr
        cy = TOP_Y + TOP_H // 2
        rx = W - M - 112                       # Light pill 672..784
        cx = x0
        if overline:
            text(parent, overline, x0, baseline(40, 'label'), 'label', overline_color, ls=1)
        if left:
            left(cx, TOP_Y)
            cx += 120 + 16
        if title:
            text(parent, title, cx, baseline(40, 'title'), 'title')
        light_label = sun = None
        if not offline:
            light, sun = pill(parent, rx - 12, TOP_Y, 124, 'Light', 'sun', cb=self.toggle_light)
            light_label = light.get_child(1)
        clock_right = rx - 12 - M
        tl = None if offline else text(parent, '', clock_right - 112, baseline(40, 'body'), 'body', TX2,
                                       width=112, align='right')
        bx = rx - M - 112 - 24 - 76           # bed block 444..520
        nx = bx - 17 - 76                      # nozzle block 351..427
        icon(parent, 'bed', bx - 4, cy - IC_S // 2, IC_S, TX3)
        bl = text(parent, '', bx + IC_S, baseline(40, 'body_s'), 'body_s', TX3 if offline else TX, width=52, align='right')
        icon(parent, 'nozzle', nx - 4, cy - IC_S // 2, IC_S, TX3)
        nl = text(parent, '', nx + IC_S, baseline(40, 'body_s'), 'body_s', TX3 if offline else TX, width=52, align='right')

        def u():
            st = self.moon.last_online if offline else self.st()
            if tl is not None:
                self.setx('tb_t', tl, 'Retrying…' if st.get('stale') else clock())
            for key, label, obj in (('tb_n', nl, 'extruder'), ('tb_b', bl, 'heater_bed')):
                temp = (st.get(obj) or {}).get('temperature')
                if temp is None:
                    self.setx(key, label, '')
                else:
                    self.set_formatted(key, label, round(num(temp)), '%d°')
            key = on, pending = self.moon.light_status(time.monotonic()) if sun is not None else (None, False)
            if sun is not None and self.cache.get('tb_l') != key:
                self.cache['tb_l'] = key
                self.snapshot_widget_changing(sun)
                recolor(sun, LIGHT if on else TX)
                self.setx('tb_light_label', light_label,
                          'Light…' if pending else 'Light on' if on else 'Light off' if on is False else 'Light')
        u()
        self.upd.append(u)
        self.current.rail_labels.append(u)

    def toggle_light(self):
        self.moon.send('light', what='Light')

    def feeding_label(self, parent, x, y, width, color, centered=False):
        fg = accent(color)
        if fg == SILVER:
            if centered:
                x += (width - measure('Feeding', 'label') - 18) // 2
            box(parent, x, y + (lh('label') - 10) // 2, 10, 10, bg=SILVER, r=CIRCLE)
            text(parent, 'Feeding', x + 18, y, 'label', SILVER)
        else:
            text(parent, 'Feeding', x, y, 'label', fg, width=width, align='center' if centered else None)


    def strip(self, x, y, w):
        sw, ch = (w - G) // 2, 68
        tiles = [Region(self.scr, x - 3 + i % 2 * (sw + G), y - 3 + i // 2 * (ch + G), sw + 6, ch + 6)
                 for i in range(4)]

        def refresh():
            gates = self.gates()
            state = self.st()
            active = loaded_gate(state.get('mmu') or EMPTY)
            printing = self.pstate() == 'printing'
            _, slot, recovered = self.moon.runout_status(state)
            changed = False
            for i, tile in enumerate(tiles):
                gate = gates[i] if i < len(gates) else None
                runout = slot == i and not recovered
                on = active == i and not runout
                changed = tile.update((gate, on, on and printing, runout), self.strip_tile,
                                      i, sw, ch, gate, on, printing, runout,
                                      before=self.snapshot_widget_changing) or changed
            return changed

        self.current.parts.append(refresh)

    def strip_tile(self, parent, i, sw, ch, gate, on, printing, runout):
        if gate is None and not runout:
            return
        present = gate and gate['ok']
        ring = WARN if runout else accent(gate['c']) if on and printing and present else None
        o = box(parent, 3, 3, sw, ch, bg=S, r=R_CARD, outline=ring)
        top = (ch - lh('body_s') - lh('caption')) // 2
        if runout:
            box(o, 12, (ch - 40) // 2, 40, 40, r=CIRCLE, border=WARN, bw=3)
            title, detail, fg = 'Slot %d' % (i + 1), 'ran out', WARN
        elif present:
            spool(o, 12, (ch - 40) // 2, 40, gate['c'], surface=S, pressed=S2)
            name = color_name(gate['c']) if not gate.get('color_missing') else 'Unknown'
            title, detail, fg = material_name(gate['mat']), name, TX2
            if on:
                top -= lh('caption') // 2
                text(o, 'Loaded', 64, top + lh('body_s') + lh('caption'), 'caption', ring or SILVER, width=sw - 76)
        else:
            spool(o, 12, (ch - 40) // 2, 40, 0, empty=True)
            title, detail, fg = 'Empty', 'Slot %d' % (i + 1), TX3
        text(o, title, 64, top, 'body_s', TX if present or runout else TX3, width=sw - 76)
        text(o, detail, 64, top + lh('body_s'), 'caption', fg, width=sw - 76)
        tap(o, lambda: (setattr(self, 'sel_slot', i), self.nav('filament')), S2)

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

    def first_slot_problem(self, rows):
        for severity in ('empty', 'mismatch', 'shared'):
            problem = next((row for row in rows if row['status'] == severity), None)
            if problem is not None:
                return problem
        return None

    def plan_problem(self, rows):
        bad = [r for r in rows if r['status'] != 'ok']
        if not bad:
            return None
        r = next((x for x in bad if x['status'] == 'empty'), None) or next((x for x in bad if x['status'] == 'mismatch'), bad[0])
        if r['status'] == 'empty':
            return 'No %s loaded' % (r['want'] or 'filament')
        if r['status'] == 'shared':
            n = sum(1 for x in rows if x['g'] == r['g'])
            return '%d colors share slot %d' % (n, r['g'] + 1)
        return 'Slot %d isn’t %s' % (r['g'] + 1, r['want'])

    # ---------------------------------------------------------------- screens: browse
    def mount_home_hero(self, view, face_status):
        from hero3d import Hero3D, loaded_filament_color
        if PROFILE_STARTUP and not self.first_frame_rendered:
            pack_start = time.monotonic()
        else:
            pack_start = None

        def colour():
            state = self.st()
            mmu = state.get('mmu') or EMPTY
            if self.pstate() == 'paused':
                runout, slot, recovered = self.moon.runout_status(state)
                if runout and not recovered and (slot is None or slot == mmu.get('gate')):
                    return None
            return loaded_filament_color(mmu, parse_hex)

        def front():
            return self.frame_pending == 'start' or self.printing()

        def frozen():
            return self.printmode.enabled and front()

        def can_animate():
            active = lv.screen_active()
            return (not self.printmode.lean and not front() and active is not None and active._pointer == view.root._pointer
                    and not self.modal_open() and not self.dimmed and not self._wake_pending
                    and (self.snapshots is None or self.snapshots.transition is None))

        hero = Hero3D(HERE, self.disp, self.touch, lambda: self.moon.light, can_animate,
                      self.guard, is_printing=self.printmode.lean_requested,
                      lean=lambda: self.printmode.lean,
                      can_cache=lambda: (not self.memory_pressure and not self.printmode.lean_requested()
                                         and (self.memory_budget is None or not self.memory_budget.level)),
                      widget_event=widget_event, delete_widgets=delete_widgets)
        if pack_start is not None:
            startup_event('Home hero pack and buffers initialized (%.1fms)' % ((time.monotonic() - pack_start) * 1000))
            frame_start = time.monotonic()
        hero.set_color(colour())
        attached = hero.attach_home(view.root)
        if pack_start is not None:
            startup_event('first Home hero frame loaded (%.1fms)' % ((time.monotonic() - frame_start) * 1000))
        if not attached:
            self.mount_static_hero(view)
            return
        view.hero3d = hero
        widget_event(view.root, lambda _: hero.suspend(), lv.EVENT_CODE.SCREEN_UNLOADED)
        view.wake_deadline = hero.wake_deadline
        view.snapshot_busy = lambda: hero.boot_frozen or hero.phase != 'idle' or hero.timer is not None

        def snapshot_key():
            pose = ((hero.frame, hero.variant, hero.color) if frozen() else
                    (0 if front() else hero.frame, bool(self.moon.light), colour()))
            return (*pose, hero.ok and hero.image is not None, face_status())

        view.snapshot_key = snapshot_key
        face = None
        face_job = None

        def draw_arc(progress):
            return hero.set_display_status((face[0], face[1], progress, face[3]))

        arc = EasedValue(MOTION, view.root, draw_arc,
                         lambda: self.live_motion_visible(view) and hero.shows_display_status)

        def update_face():
            nonlocal face, face_job
            old, face = face, face_status()
            snap = old is None or old[0] != face[0] or face_job != self.print_seq
            face_job = self.print_seq
            if face[0] not in ('printing', 'heating'):
                MOTION.stop(view.root)
                arc.value = arc.target = None
                return hero.set_display_status(face)
            changed = arc.set(face[2], snap=snap)
            return draw_arc(arc.value) or changed  # A new caption or colour can share the current arc.

        def retain_hero():
            active = lv.screen_active()
            if self.modal_open() and active is not None and active._pointer == view.root._pointer:
                return False
            # Keep the decoded pose pinned when Print's Menu reopens Home.
            changed = not frozen() and hero.update(colour(), allow_intro=False, front=front())
            return (self.first_frame_rendered and update_face()) or changed

        view.parts.append(retain_hero)
        next_tint = 0.0

        def update_hero():
            nonlocal next_tint
            safe = self.printmode.speculative and not self.touching() and not self.memory_pressure
            if hero.boot_frozen or self.modal_open() or frozen():
                return
            if self.printmode.lean and not hero.needs_live_frame:
                return
            color = colour()
            hero.update(color, allow_intro=safe, front=front())
            if self.memory_budget is None and safe and not self.printmode.lean_requested() and can_animate():
                now = time.monotonic()
                if now >= next_tint:
                    next_tint = now + 1
                    if hero.cache_worker is not None or (not _thumb_cache.decode_active() and available_kib() >= 68 * 1024):
                        hero.poll_tint(color)

        view.upd.append(update_hero)
        return hero

    def mount_static_hero(self, view):
        try:
            view.hero_fallback = image_dsc_from_bin(os.path.join(HERE, 'assets', 'hero.bin'))
        except OSError as exc:
            log.warning('Home hero fallback unavailable: %s', exc)
        else:
            image_from_dsc(view.root, *HOME_HERO_RECT[:2], view.hero_fallback[0]).move_background()

    def active_home_hero(self):
        if self.view == BROWSE_VIEWS['home']:
            return getattr(self.screens.get(self.view), 'hero3d', None)
        return None

    def live_motion_visible(self, view):
        if self.current is not view or self.dimmed or self._wake_pending or self.modal_open():
            return False
        active = lv.screen_active()
        return active is not None and active._pointer == view.root._pointer

    def scr_home(self):
        from hero_display import printer_face_status
        view = self.current

        def face_status():
            state = self.st()
            runout, _, loaded = self.moon.runout_status(state)
            face = printer_face_status(state, target=self.heater('extruder')[1], runout=runout and not loaded)
            if face[0] == 'error' and self.err_seen == self.print_seq:
                if (state.get('webhooks') or EMPTY).get('state') in (None, 'ready'):
                    return 'ready', 0, 0, None
            if face[0] in ('ready', 'heating', 'printing'):
                phase, heat = self.print_phase()
                if phase or (heat and face[0] != 'printing'):
                    if heat and heat[2] > 0:
                        _, current, target = heat
                        return 'heating', max(0, current), heat_percent(max(0, min(1, current / target))), None
                    # The heating face also covers the preparation phase before the first target.
                    return 'heating', max(0, round(self.heater('extruder')[0])), 0, None
            return face

        self.mount_home_hero(self.current, face_status)
        self.rail()
        self.topbar(X0, 'Kobra S1')
        rx, rw = STATUS_X, STATUS_W
        by = BODY_Y + 160 + G
        card = Region(self.scr, rx, BODY_Y, rw, 160)
        action = Region(self.scr, rx, by, rw, ACT_H)
        self.strip(rx, by + ACT_H + G, rw)
        phase_label = progress_label = progress_bar = start = phase = bar_phase = None
        tx, tw = 160, rw - 176

        def draw_card(parent, fn, m, phase, starting, history, color):
            nonlocal phase_label, progress_label, progress_bar
            phase_label = progress_label = progress_bar = None
            if not fn and not phase:
                o = box(parent, 0, 0, rw, 160, r=R_CARD, border=S2, bw=HAIR)
                inset = PAD - HAIR
                icon(o, 'empty', inset, inset, 48, TXOFF)
                label = 'No print files yet' if self.moon.files_ready else 'Loading files…'
                text(o, label, inset + 48 + G, ty(inset + 24, 'title'), 'title')
                if self.moon.files_ready:
                    wrap(o, SLICER_HINT, inset, 72 - HAIR, 'caption', TX2, rw - 2 * PAD, 3)
                return
            o = box(parent, 0, 0, rw, 160, bg=S, r=R_CARD)
            thumb_box(o, 16, 16, 128, 128, m)
            y = 14 + lh('label') + 4
            if phase:
                tint = WARN if phase == 'Paused' else color
                phase_label = text(o, phase, tx, 12, 'label', tint)
                name_text(o, short_name(fn), tx, y, 'body_s', tw, 2)
                progress_label = text(o, '', tx, 88, 'caption', TX2, width=tw, lines=2)
                progress_label.set_long_mode(lv.LABEL_LONG_MODE.CLIP)  # Only the explicit break between progress and ETA.
                _, progress_bar = bar(o, tx, 136, tw, 8, tint, track=S3, marker=False,
                                      visible=lambda: self.live_motion_visible(view))
                self.cache.pop('h_phase', None)
                self.cache.pop('h_p', None)
            else:
                name = name_text(o, short_name(fn), tx, y, 'body_s', tw, 3)
                text(o, 'STARTING' if starting else 'LAST PRINT' if history else 'NEWEST FILE', tx, 14, 'label', TX3, ls=1)
                elapsed = dur(m['time']) if m and m.get('time') else ''
                prefix = elapsed + ' · ' if elapsed else ''
                material = file_material(fn, m, fits=lambda s: measure(prefix + s, 'caption') <= tw)
                text(o, prefix + material if material else elapsed, tx, name.get_y() + name.get_height() + 4,
                     'caption', TX2, width=tw)
            tap(o, self.back_to_print if phase else lambda: self.open_start(fn), S2)

        def draw_action(parent, fn, printing, starting, history):
            nonlocal start
            start = None
            if printing:
                button(parent, 0, 0, rw, ACT_H, 'Back to print', 'pri', cb=self.back_to_print)
            elif starting:
                start = button(parent, 0, 0, rw, ACT_H, 'Starting…', 'busy', sub='Waiting for the printer')
                for key in ('start_step', 'start_label', 'start_progress'):
                    self.cache.pop(key, None)
            elif fn:
                button(parent, 0, 0, rw, ACT_H, 'Print again' if history else 'Print', 'pri',
                       'again' if history else 'play', cb=lambda: self.open_start(fn))
            else:
                button(parent, 0, 0, rw, ACT_H, 'Files', 'pri', 'folder', cb=lambda: self.nav('files'))

        def refresh():
            nonlocal phase
            ps = self.pstate()
            printing, starting = ps in ACTIVE, self.frame_pending == 'start'
            recent = self.moon.files
            hist = next((j for j in self.moon.history if j.get('exists', True)), None)
            last = hist['filename'] if hist else (recent[0]['path'] if recent else None)
            if starting and self.started_file:
                last = self.started_file
            fn = self.cur_file() if printing else last
            metadata = self.meta(fn) if fn else None
            phase = home_print_phase(ps, *self.print_phase()) if printing else None
            color = HEAT if phase == 'Heating' else SILVER
            key = (fn, metadata, thumbnail_key(metadata), phase, starting, bool(hist), color,
                   self.moon.files_ready)
            changed = card.update(key, draw_card, fn, metadata, phase, starting, bool(hist), color,
                                  before=self.snapshot_widget_changing)
            return action.update((fn, printing, starting, bool(hist)), draw_action,
                                 fn, printing, starting, bool(hist), before=self.snapshot_widget_changing) or changed

        def live():
            nonlocal bar_phase
            if progress_label is not None:
                heat = self.heating_step() if phase == 'Heating' else None
                status, progress, caption = home_progress(phase, self.progress(), heat, lambda: dur(self.time_left()))
                self.setx('h_phase', phase_label, status)
                self.setx('h_p', progress_label, caption)
                progress_bar(progress, self.snapshot_widget_changing, snap=bar_phase != status or phase == 'Paused')
                bar_phase = status
            if start is not None:
                self.update_starting_button(start)

        self.current.parts.append(refresh)
        self.upd.append(live)

    def sorted_files(self):
        files = self.moon.files
        if self.sort == 'new':
            return files
        if self._sorted_from is not files:
            self._sorted_from = files
            self._sorted_files = sorted(files, key=lambda f: short_name(f['path']).lower())
        return self._sorted_files

    def files_turn(self, delta, *, swipe=False):
        pages = max(1, (len(self.moon.files) + FILES_PAGE_SIZE - 1) // FILES_PAGE_SIZE)
        page = max(0, min(self.files_page + delta, pages - 1))
        if self.files_page != page:
            if not swipe:
                self.reset_files_motion(self.current)
            self.files_page = page
            self.render()

    def request_files_window(self, *, shown, growth=False):
        files = self.sorted_files()
        size = FILES_PAGE_SIZE
        page = self.files_page = max(0, min(self.files_page, (len(files) - 1) // size))
        start = page * size
        current = files[start:start + size]
        wanted = current
        read_ahead = self.files_thumbs.allow_read_ahead
        if self.memory_budget is None:
            expanded = not self.printmode.lean_requested() and read_ahead
            if expanded and shown:
                wanted = current + files[start + size:start + 2 * size] + files[max(0, start - size):start]
            retain_window = shown or not self.printmode.lean_requested()
        else:
            expanded = self.files_thumbs.allow_page_prefetch and (shown or self.growth_files_page == page)
            if expanded and shown:
                wanted = current + files[start + size:start + 2 * size] + files[max(0, start - size):start]
            retain_window = shown or expanded
        if self.memory_budget is None:
            self.moon.prefetch_file_metadata(wanted if shown or read_ahead else ())
        else:
            if shown:
                paths = frozenset(record['path'] for record in current)
                if paths != self.visible_file_paths:
                    self.visible_file_paths = paths
                    self.rearm_growth()
            if shown or growth:
                self.moon.prefetch_file_metadata(wanted)
        rows = {}
        for record in wanted:
            key = file_revision(record)
            metadata = self.moon.file_metadata(key)
            rows[key] = metadata
        sources = {key: thumbnail_key(m) if m is not None or self.moon.prefetch_settled((key,)) else None
                   for key, m in rows.items()} if retain_window else {}
        if self.memory_budget is not None and shown and not growth:
            visible = tuple(sources.items())[:len(current)]
            if any(source and key not in self.files_thumbs.ready for key, source in visible):
                self.make_foreground_memory_room()
        self.files_thumbs.request(sources, len(current) if shown else 0)
        return rows, len(current)

    def tint_child_running(self):
        home = self.screens.get(BROWSE_VIEWS['home'])
        hero = getattr(home, 'hero3d', None)
        worker = getattr(hero, 'cache_worker', None)
        return worker is not None and worker.poll() is None

    def make_foreground_memory_room(self):
        # Visible Files decoding still runs under pressure. Give the PNG and
        # crop workspace room by returning optional, unbound previews first.
        workspace_kib = VISIBLE_WORK_KIB
        if self.tint_child_running():
            workspace_kib += TINT_RESERVE_KIB
        _thumb_cache.reclaim_for_visible(GROW_KIB + GROW_MARGIN_KIB + workspace_kib)

    def warm_rich_previews(self):
        if _thumb_cache.waiting:
            return
        home = self.screens.get(BROWSE_VIEWS['home'])
        tint_retry = None
        if (hero := getattr(home, 'hero3d', None)) is not None:
            from rich_tints import RichTints, loaded_colours

            if not hasattr(home, 'rich_tints'):
                home.rich_tints = RichTints(hero, self.memory_budget.can_grow)
            tints = home.rich_tints
            if self.current is not home or (not hero.pressed and not hero.motion and not hero.intro_pending):
                hero.prepare_tint()
            colours = loaded_colours(self.st().get('mmu'))
            active = tints.hero.cache_sig
            if active is not None:
                colours = (active, *(colour for colour in colours if colour != active))
            tints.service(time.monotonic(), colours)
            if tints.disk_parked and not tints.ready():
                tint_retry = tints.defer_until
            elif not tints.ready():
                if self.memory_budget.growth_blocked_at is not None:
                    self.growth_pending = False
                else:
                    self.schedule_growth(max(.25, tints.defer_until - time.monotonic()))
                return
        if self.growth_previews is None:
            records = self.sorted_files()[:128]
            self.moon.prefetch_file_metadata(records)
            revisions = tuple(map(file_revision, records))
            if not self.moon.prefetch_settled(revisions):
                return
            self.growth_previews = iter(revisions)
        for revision in self.growth_previews:
            if _thumb_cache.preview_full(256, PREVIEW_H):
                break
            if self.idle_input_pending():
                self.growth_previews = None
                self.schedule_growth(.2)
                return
            meta = self.moon.file_metadata(revision)
            source = thumbnail_source(meta) if meta else None
            if source is not None and _thumb_cache.prewarm(source, 256, PREVIEW_H, radius=R_CARD, background=WELL, outside=BG):
                return
            if self.memory_budget.growth_blocked_at is not None:
                break
        if tint_retry is None:
            self.growth_pending = False
        else:
            self.schedule_growth(max(.25, tint_retry - time.monotonic()))
        self.heap_trim.warmup_done()

    def scr_files(self):
        self.rail()
        self.topbar(120, 'Files')
        count = text(self.scr, '', X0 + 164, ty(96, 'caption'), 'caption', TX3, width=120)

        def change_sort():
            self.reset_files_motion(view)
            self.sort = 'name' if self.sort == 'new' else 'new'
            self.files_page = 0
            self.render()

        sort, newest = pill(self.scr, 120, 72, 148, '', IC['sort'], cb=change_sort)
        alphabetical = icon(sort, 'sort_az', 12, (TOP_H - IC_S) // 2, IC_S)
        sort_label = text(sort, '', 46, 13, 18, 's', width=96)
        pager = box(self.scr, 544, 64, 240, 64)
        number = text(pager, '', 0, 20, 18, 'm', TX2, width=88, align='right')
        arrows = {}
        for x, glyph, delta in ((104, 'back', -1), (176, 'fwd', 1)):
            # Clip the expanded hit area to this arrow's own 64 px square.
            hit = box(pager, x, 0, 64, 64)
            arrow = box(hit, 0, 8, 64, 48, bg=S, r=R_CTL)
            mark = icon(arrow, IC[glyph], 0, 0, 28)
            mark.center()
            tap(arrow, lambda delta=delta: self.files_turn(delta), S2, ext=8)
            arrows[delta] = arrow, mark
        empty = box(self.scr, 120, 184, 664, 170)
        mark = icon(empty, IC['folder'], 0, 0, 48, TX3)
        mark.align(lv.ALIGN.TOP_MID, 0, 0)
        heading = text(empty, '', 0, 64, 'title', width=CW, align='center')
        hint = text(empty, SLICER_HINT, 0, 100, 'caption', TX2, width=CW, align='center', lines=2)
        width = 664
        pitch = width + G
        viewport = scroll_clip(self.scr, 120, 128, width, 336)
        strip = box(viewport, -pitch, 0, 3 * pitch, 336)
        view = self.current
        view.files_drag_surface = strip
        view.files_grid, view.files_tiles = make_grid(self, strip, pitch, width)
        view.files_drag_x = 0
        view.files_pitch = pitch
        view.files_preview = None
        view.files_preview_tiles = ()
        view.files_preview_delta = 0
        view.files_arrows = {delta: item[0] for delta, item in arrows.items()}
        view.files_ready = None
        previous = None

        def refresh():
            nonlocal previous
            ready_revision = self.files_thumbs.ready_revision
            ready = self.files_thumbs.ready
            failures = self.files_thumbs.failures
            read_ahead = self.files_thumbs.allow_read_ahead
            rows, visible = self.request_files_window(shown=self.view == view.key)
            total = len(self.moon.files)
            pages = max(1, (total + FILES_PAGE_SIZE - 1) // FILES_PAGE_SIZE)
            loading = not total and not self.moon.files_ready
            ip = self.moon.net.get('ip') if not total and not loading else None
            toolbar = total, self.sort, self.files_page, pages, loading, ip
            changed = toolbar != previous
            if changed:
                self.setx('files_count', count, '%d file%s' % (total, '' if total == 1 else 's'))
                by_name = self.sort == 'name'
                self.setx('files_sort', sort_label, 'A to Z' if by_name else 'Newest')
                files_hidden(newest, by_name)
                files_hidden(alphabetical, not by_name)
                self.setx('files_number', number, '%d / %d' % (self.files_page + 1, pages))
                if not total:
                    self.setx('files_empty_heading', heading, 'Loading files…' if loading else 'No print files yet')
                    self.setx('files_empty_hint', hint, SLICER_HINT.replace('the printer', ip) if ip else SLICER_HINT)
                    files_hidden(hint, loading)
                files_hidden(empty, total != 0)
                files_hidden(count, not total)
                files_hidden(sort, not total)
                files_hidden(pager, pages == 1)
                self.set_files_arrows(view, arrows, pages)
                previous = toolbar
            gates = self.gates()
            mapping = (self.st().get('mmu') or {}).get('ttg_map')
            visible_keys = list(rows)[:visible]
            for i, tile in enumerate(view.files_tiles):
                key = visible_keys[i] if i < visible else None
                changed = self.refresh_file_tile(tile, key, rows.get(key), ready.get(key), gates, mapping) or changed
            if changed:
                clear_grid_image(self, view.files_grid)
            if self.view == view.key:
                self.files_thumbs.page_drawn(visible_keys, ready, failures, ready_revision)
                warm_preview(self, view, refresh=True)
            view.files_ready = ready_revision
            view.files_read_ahead = read_ahead
            return changed

        self.current.parts.append(refresh)

    def set_files_arrows(self, view, arrows, pages):
        for delta, (arrow, mark) in arrows.items():
            enabled = 0 <= self.files_page + delta < pages
            if enabled == (delta in view.files_arrows):
                continue
            if enabled:
                view.files_arrows[delta] = arrow
                arrow.add_flag(lv.OBJ_FLAG.CLICKABLE)
            else:
                del view.files_arrows[delta]
                arrow.remove_flag(lv.OBJ_FLAG.CLICKABLE)
                MOTION.stop(arrow)
                PRESSED_FILLS.pop(arrow._pointer, None)
                PRESS_RELEASES.pop(arrow._pointer, None)
                arrow.remove_state(lv.STATE.USER_1)
            set_fill(arrow, S if enabled else DIM)
            recolor(mark, TX if enabled else TX3)

    def make_file_tile(self, grid, index):
        tile = box(grid, index % 3 * 224, index // 3 * 172, 216, 164, bg=S, r=16)
        tile.file_path = None
        tile.file_plan = None
        files_hidden(tile, True)
        preview = box(tile, 8, 8, FILES_THUMB_W, FILES_THUMB_H, bg=FILES_WELL, r=8)
        tile.preview = lv.image(preview)
        tile.preview.remove_flag(lv.OBJ_FLAG.CLICKABLE)
        tile.no_image = preview_placeholder(preview, FILES_THUMB_W, FILES_THUMB_H - FILES_THUMB_BAND)
        files_hidden(tile.no_image, True)
        tile.preview_source = None
        tile.preview_pixels = None
        files_hidden(tile.preview, True)

        def release_image(_):
            if tile.preview_source:
                lv._lvgl.lv_image_cache_drop(tile.preview_source[0])
                tile.preview_source = None
                tile.preview_pixels = None

        widget_event(tile.preview, release_image, lv.EVENT_CODE.DELETE)
        tile.name = text(tile, '', 12, 116, 'label', width=192, lines=2)
        tile.name.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
        tile.chip = Region(tile, 16, 80, 192, 24)
        tap(tile, lambda: self.open_start(tile.file_path), S2,
            accept=lambda: tile.file_path and self.files_tap())
        return tile

    def refresh_file_tile(self, tile, key, metadata, pixels, gates, mapping):
        path = key[0] if key else None
        same_file = path == tile.file_path
        changed = not same_file
        if changed:
            files_hidden(tile, path is None)
            tile.file_path = path
        changed = refresh_file_title(tile, path, self.moon, short_name) or changed
        if pixels is not tile.preview_pixels:
            trace = _thumb_cache.trace
            start = time.monotonic_ns() if trace is not None else None
            old = tile.preview_source
            tile.preview_source = files_image_source(lv, pixels) if pixels is not None else None
            descriptor = tile.preview_source[0] if tile.preview_source else lv.ffi.NULL
            lv._lvgl.lv_image_set_src(tile.preview._pointer, descriptor)
            if old is not None:
                lv._lvgl.lv_image_cache_drop(old[0])
            files_hidden(tile.preview, pixels is None)
            tile.preview_pixels = pixels
            if trace is not None and pixels is not None and self.current.key == self.view:
                trace.publish(files_cache_name(key), start)
            changed = True
        if path is None:
            return changed
        sources = thumbnail_key(metadata)
        unavailable = (not sources and (metadata is not None or self.moon.prefetch_settled((key,))) or
                       bool(sources) and self.files_thumbs.failures.get(key) == sources)
        hidden = pixels is not None or not unavailable
        if hidden != tile.no_image.has_flag(lv.OBJ_FLAG.HIDDEN):
            files_hidden(tile.no_image, hidden)
            changed = True
        deleting = self.moon.command(('delete', path)) is not None
        plan = (key, metadata, gates, mapping, self.overrides.get(path), deleting)
        if plan == tile.file_plan:
            return changed
        tile.file_plan = plan
        problem = self.first_slot_problem(self.plan(path, metadata)) if metadata else None
        return tile.chip.update((path, metadata, problem, deleting), self.draw_file_chip,
                                path, metadata, problem, deleting,
                                motion=self.surfaces if same_file else None) or changed

    def draw_file_chip(self, parent, path, metadata, problem, deleting):
        if deleting:
            text(parent, 'Deleting…', 0, 0, 'label', TX2, width=192)
        elif metadata is not None:
            self.file_chip(parent, 0, 0, 192, path, metadata, problem)

    def file_chip(self, p, x, y, maxw, path, m, problem):
        """Meta chip with measured, always-unclipped copy for problems."""
        prob = problem
        fill = S
        if prob:
            dots = []
            status = prob['status']
            col = BAD if status == 'empty' else WARN
            fill = BAD_S if status == 'empty' else S
            if status == 'empty':
                s = 'No %s loaded' % (prob['want'] or 'filament')
                fallback = 'No matching slot'
            elif status == 'mismatch':
                s = 'Slot %d isn’t %s' % (prob['g'] + 1, prob['want'])
                fallback = 'Slot %d mismatch' % (prob['g'] + 1)
            else:
                s = 'Shared slot %d' % (prob['g'] + 1)
                fallback = 'Shared slot'
            if measure(s, 'caption') > maxw - 40:
                s = fallback
        else:
            dots = [tl['color'] for tl in m.get('tools', [])][:4]
            mat = file_material(path, m)
            s, col = ' · '.join(b for b in (mat, dur(m['time']) if m.get('time') else '') if b), TX2
        if not s and not dots:
            return
        # Four dots are a compact overlapping group so the duration still fits at the real font width.
        pitch = 9 if len(dots) == 4 else 14
        dot_w = 12 + (len(dots) - 1) * pitch if dots else 0
        tx = 32 if prob else 8 + dot_w + (6 if dots and s else 0)
        needed = tx + (measure(s, 'caption') if s else 0) + 8
        chip = box(p, x, y, min(maxw, needed), 24, bg=fill, r=R_IN)
        if prob:
            icon(chip, 'circle-alert' if status == 'empty' else 'triangle-alert', 8, 4, 16, col)
        for i, c in enumerate(dots):
            dx = 8 + pitch * i
            if len(dots) == 4 and i:
                if ui_type.ICONS_ and ui_type.ICONS_.get('chip-separator', 16) is not None:
                    icon(chip, 'chip-separator', dx - 2, 4, 16, S)
                else:
                    box(chip, dx - 1, 5, 15, 15, bg=S, r=CIRCLE)
            dark = c is not None and hsl(c)[2] < .3
            if dark and ui_type.ICONS_ and ui_type.ICONS_.get('chip-dark-rim', 12) is not None:
                icon(chip, 'chip-dark-rim', dx, 6, 12, DARK_RIM)
                icon(chip, 'chip-dark-fill', dx, 6, 12, BG)
            elif dark:
                box(chip, dx, 6, 12, 12, bg=BG, r=CIRCLE, border=DARK_RIM, bw=2)
            else:
                box(chip, dx, 6, 12, 12, bg=c if c is not None else TXOFF, r=CIRCLE)
        if s:
            if prob or needed <= maxw:
                l = text(chip, s, tx, 1, 'caption', col)
                l.set_width(lv.SIZE_CONTENT)
                l.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
            else:
                text(chip, s, tx, 1, 'caption', col, width=maxw - tx - 8)

    def open_start(self, path):
        self.start_file = path
        self.tab = 'start'
        self.render()

    def scr_start(self):
        self.rail()
        self.topbar(X0, left=lambda x, y: pill(self.scr, x, y, 120, 'Files', 'back', cb=lambda: self.nav('files')))
        missing = Region(self.scr, X0, BODY_Y, CW, H - BODY_Y - M)
        thumb = Region(self.scr, X0, BODY_Y, 256, PREVIEW_H)
        details = Region(self.scr, X0 + 272, BODY_Y - 5, CW - 272, 164)
        pending = Region(self.scr, X0, CHOICE_Y, CW, CHOICE_PITCH + 64)
        hint = Region(self.scr, X0 + 272, 120, CW - 272, 54)
        slots = [Region(self.scr, X0 - 3, CHOICE_Y - 3, CW + 6, 70) for _ in range(4)]
        delete = Region(self.scr, X0 + 440 + G, ACT_Y, 216, ACT_H)
        submit = Region(self.scr, X0, ACT_Y, 440, ACT_H)
        prior_plan = None
        directory = ''
        rows = []
        labels = {}
        known = None
        present = False

        def draw_missing(parent, show):
            if show:
                icon(parent, 'empty', (CW - 48) // 2, 88, 48, TXOFF)
                text(parent, 'That file is gone', 0, 152, 'title', width=CW, align='center')
                text(parent, 'It was deleted or renamed on the printer.', 0, 156 + lh('title'), 'caption',
                     TX2, width=CW, align='center')
                button(parent, 0, ACT_Y - BODY_Y, CW, ACT_H, 'Back to files', 'pri', 'back',
                       cb=lambda: self.nav('files'))

        def draw_thumb(parent, path, m):
            if path:
                thumb_box(parent, 0, 0, 256, PREVIEW_H, m, r=R_CARD, outside=BG)

        def draw_delete(parent, path, in_use, deleting):
            if path:
                if deleting:
                    button(parent, 0, 0, 216, ACT_H, 'Deleting…', 'busy')
                else:
                    button(parent, 0, 0, 216, ACT_H, 'Delete', 'dim' if in_use else 'dng', 'delete',
                           sub='in use' if in_use else 'Hold 1 s', hold_tip=None,
                           on_hold=None if in_use else lambda: self.delete_file(path))

        def refresh():
            nonlocal prior_plan, rows, labels, known, present, directory
            path, files = self.start_file, self.moon.files
            if known is None or known[0] != path or known[1] is not files:
                present = bool(path and any(f['path'] == path for f in files))
                directory = directory_context(path, files, short_name) if present else ''
                known = path, files
            path = path if present else None
            m = self.meta(path) if path else None
            gates = self.gates()
            mapping = (self.st().get('mmu') or {}).get('ttg_map')
            plan = (path, m, gates, mapping, self.overrides.get(path))
            if plan != prior_plan:
                rows = self.plan(path, m) if m is not None else []
                labels = slot_material_labels((row['want'] for row in rows), gates)
                prior_plan = plan
            n = min(4, len(rows))
            cw = CW if n == 1 else (CW - G) // 2
            changed = missing.update(not present, draw_missing, not present)
            changed = thumb.update((path, thumbnail_key(m), m is not None), draw_thumb, path, m) or changed
            changed = details.update((path, m, directory), self.start_header, path, m, directory) or changed
            waiting = path is not None and m is None
            changed = pending.update(waiting, draw_pending_choices, waiting) or changed
            for i, region in enumerate(slots):
                row = rows[i] if i < n else None
                gate = gates[row['g']] if row and row['g'] is not None else None
                want = labels[row['want']] if row else ''
                loaded = labels[gate['mat']] if gate else '?'
                key = (path, row, gate, cw, want, loaded)
                if region.update(key, self.start_slot_tile, cw, path, row, gate, want, loaded):
                    region.obj.set_size(cw + 6, 70)
                    region.obj.set_pos(X0 - 3 + (i % 2) * (cw + G), CHOICE_Y - 3 + (i // 2) * CHOICE_PITCH)
                    changed = True
            problem = self.first_slot_problem(rows)
            meta_failed = (m or {}).get('failed')
            heading = details.obj.get_child(0) if path else None
            wrapped = heading is not None and '\n' in heading.get_text()
            if heading is not None:
                hint.obj.set_y(max(120, BODY_Y - 5 + heading.get_height() + 4))
            changed = hint.update((problem, gates, labels, m is not None, meta_failed, wrapped), self.start_hint,
                                  m is not None, meta_failed, problem, gates, labels, wrapped) or changed
            printing = self.printing()
            in_use = printing and self.cur_file() == path
            args = path, in_use, self.moon.command(('delete', path)) is not None
            changed = delete.update(args, draw_delete, *args) or changed
            starting = self.frame_pending == 'start'
            changed = submit.update((path, rows, printing, starting, m is not None), self.start_submit,
                                    path, rows, printing, starting, m is not None) or changed
            return changed

        self.current.parts.append(refresh)

    def start_header(self, parent, path, m, directory):
        if not path:
            return
        w = CW - 272
        start_title(parent, short_name(path), directory, w, tap, lambda: self.show_start_filename(path))
        label_y = baseline(220, 'caption') - BODY_Y
        if m is None:
            for i in range(3):
                box(parent, i * 132, label_y - lh('body_s'), 64, 20, bg=S, r=4)
            return
        if m.get('failed'):
            return
        values = (dur(m['time']) if m.get('time') else '', '%d g' % round(num(m['weight'])) if m.get('weight') else '',
                  str(m['layers']) if m.get('layers') else '')
        for i, (label, value) in enumerate(zip(('Time', 'Filament', 'Layers'), values)):
            x = i * 132
            text(parent, value or '\u2014', x, label_y - lh('body_s'), 'body_s', width=120)
            text(parent, label, x, label_y, 'caption', TX3, width=120)

    def show_start_filename(self, path):
        panel, close = self.open_overlay(80, 84, 640, 312)
        self.overlay_scroll = filename_scroll(panel, path, MOTION)
        button(panel, 24, 224, 592, 64, 'Close', 's2', cb=close)

    def start_slot_tile(self, parent, cw, path, row, gate, want, loaded):
        if row is None:
            return
        match = slot_match(row['want'], row['color'], gate)
        bad = row['status'] != 'ok'
        severity = BAD if row['status'] == 'empty' else WARN
        o = box(parent, 3, 3, cw, 64, bg=S, r=R_CARD, outline=severity if bad else None)
        top = (64 - lh('label') - lh('caption')) // 2
        if match == 'different_color' and row['status'] in ('ok', 'shared'):
            spool(o, 12, (64 - 28) // 2, 28, gate['c'], surface=S, pressed=S2)
            draw_slot_colors(o, cw, top, row, gate, loaded)
        else:
            show_loaded = gate and row['status'] != 'mismatch'
            c = gate['c'] if show_loaded else row['color']
            material = loaded if show_loaded else want or 'Any'
            name = color_name(c) if not (show_loaded and gate.get('color_missing')) else ''
            spool(o, 16, 16, 32, c if c is not None else SILVER, surface=S, pressed=S2)
            text(o, material, 60, top, 'label', width=cw - 232)
            text(o, name or 'Unknown', 60, top + lh('label'), 'caption', TX2, width=cw - 232)
            tx = cw - 164
            text(o, 'Slot %d' % (row['g'] + 1) if gate else 'No slot', tx, top, 'label', TX if gate else BAD, width=124)
            detail, fg = {'shared': ('Shared slot', WARN), 'mismatch': (loaded + ' loaded', WARN),
                          'empty': ('pick one', BAD)}.get(row['status'],
                          ('Matches', OK) if match == 'match' else ('Color unknown', TX2) if match == 'unknown_color'
                          else ('Check material', TX2))
            if row['status'] == 'mismatch' and measure(detail, 'caption') > 124:
                detail = loaded
            text(o, detail, tx, top + lh('label'), 'caption', fg, width=124)
            if fg == OK:
                icon(o, 'check', tx + measure(detail, 'caption') + 4,
                     top + lh('label') + (lh('caption') - 16) // 2, 16, OK)
        icon(o, 'down', cw - 12 - IC_S, (64 - IC_S) // 2, IC_S, TX2)
        tap(o, lambda: self.pick_slot(path, row), S2)

    def start_hint(self, parent, received, meta_failed, problem, gates, labels, wrapped):
        if not received:
            return
        if problem:
            status = problem['status']
            want = labels[problem['want']]
            if status == 'empty':
                why = 'No slot has %s loaded. Load a spool or pick a slot.' % (want or 'filament')
            elif status == 'shared':
                why = 'Colors share slot %d. Tap a row to pick another slot.' % (problem['g'] + 1)
            else:
                why = 'Slot %d has %s.\nFile needs %s.' % (
                    problem['g'] + 1, labels[gates[problem['g']]['mat']], want)
            wrap(parent, status_lines(why), 0, 0, 'label', BAD if status == 'empty' else WARN, CW - 272, 2)
        elif meta_failed:
            wrap(parent, status_lines('Couldn’t read this file’s details. Check the slot below.'), 0, 0, 'label', WARN, CW - 272, 2)
        elif not wrapped:
            text(parent, 'Tap a row to use another slot.', 0, 0, 'caption', TX3, width=CW - 272)

    def start_submit(self, parent, path, rows, printing, starting, received):
        if not path:
            return
        problem = self.first_slot_problem(rows)
        if printing:
            button(parent, 0, 0, 440, ACT_H, 'Start print', 'dim', 'play', sub='after the current print')
        elif starting:
            button(parent, 0, 0, 440, ACT_H, 'Starting…', 'busy', sub='Waiting for the printer')
        elif not received:
            button(parent, 0, 0, 440, ACT_H, 'Start print', 'busy', sub='reading the file')
        elif problem and problem['status'] == 'empty':
            button(parent, 0, 0, 440, ACT_H, 'Start print', 'dim', 'play', sub='pick a slot above')
        elif problem:
            button(parent, 0, 0, 440, ACT_H, 'Start anyway', 'n', 'play',
                   sub='Hold · material differs' if problem['status'] == 'mismatch' else 'Hold · colors share a slot',
                   on_hold=lambda: self.start_print(path, rows))
        else:
            button(parent, 0, 0, 440, ACT_H, 'Start print', 'pri', 'play', cb=lambda: self.start_print(path, rows))

    def open_overlay(self, x, y, w, h, *, kind='dialog'):
        self.close_overlay()
        self.surfaces.clear_exit()
        settle_presses()
        ov = self.overlay = box(lv.layer_top(), 0, 0, W, H, bg=BG, opa=SCRIM_OPA)
        if (hero := self.active_home_hero()) is not None:
            hero.suspend()
        pnl = box(ov, x, y, w, h, bg=S, r=R_DLG)
        pnl.add_flag(lv.OBJ_FLAG.CLICKABLE)    # taps inside the panel don't close it

        def close():
            if self.overlay is ov:
                self.close_overlay()
                self.render_pending = True

        tap(ov, close, mix(BG, TX, .10))
        self.surfaces.enter(pnl, kind)
        MOTION.request_frame()
        return pnl, close

    def close_overlay(self):
        ov = self.overlay
        self.overlay = self.overlay_update = None
        self.overlay_scroll = None
        if ov is not None:
            self.request_update()
            ov.add_flag(lv.OBJ_FLAG.HIDDEN)
            delete_widgets(ov)
            MOTION.request_frame()

    def refresh_overlay(self):
        if self.overlay_update is None:
            return
        try:
            if self.overlay_update() and self.overlay is not None:
                self.overlay.update_layout()
                MOTION.request_frame()
        except Exception:
            log.exception('dialog refresh failed')
            self.close_overlay()

    def pick_slot(self, path, row):
        tool = row['t']
        pnl, close = self.open_overlay(80, 60, 640, 360)
        ov = self.overlay
        text(pnl, 'Choose filament slot', 24, 18, 'title')
        request = text(pnl, '', 24, 54, 'caption', TX2, width=592, lines=2)
        request_text = None
        width = 598
        height = 150
        viewport = scroll_clip(pnl, 21, 113, width, height)
        choices = Region(viewport, 0, 0, width, height)
        scroll = self.overlay_scroll = ScrollSurface(viewport, choices.obj, 'x', width)
        first_choices = True

        def draw_choices(parent, gates, selected, want, color, labels):
            nonlocal first_choices
            columns = min(4, len(gates))
            bw = 134 if len(gates) > 4 else (592 - G * (columns - 1)) // columns
            pitch = bw + G
            scroll.resize(MOTION, len(gates) * pitch - G + 6)
            if first_choices and selected is not None and selected >= columns:
                scroll.shift(scroll.clamp(-(selected - columns + 1) * pitch))
            first_choices = False
            for i, g in enumerate(gates):
                o = box(parent, 3 + i * pitch, 3, bw, height - 6, bg=S2 if g['ok'] else DIM, r=R_CARD,
                        outline=TX if i == selected else None)
                spool(o, (bw - 40) // 2, 8, 40, g['c'] if g['ok'] else None, empty=not g['ok'],
                      surface=S2, pressed=S3 if g['ok'] else None)
                text(o, 'Slot %d' % (i + 1), 0, 52, 'label', TX if g['ok'] else TX3, width=bw, align='center')
                match = slot_match(want, color, g)
                detail, fg = {'match': ('Matches', OK), 'different_color': ('Color differs', WARN),
                              'mismatch': ('Type differs', WARN), 'empty': ('Empty', TXOFF)}.get(match, ('Check spool', TX2))
                if g['ok']:
                    text(o, labels[g['mat']], G, 52 + lh('label'), 'caption', TX2, width=bw - 2 * G, align='center')
                    if not g.get('color_missing'):
                        text(o, color_name(g['c']), G, 52 + lh('label') + lh('caption'), 'caption', TX2,
                             width=bw - 2 * G, align='center')
                detail_y = 52 + lh('label') + 2 * lh('caption')
                if match == 'match':
                    detail_w = measure(detail, 'caption')
                    detail_x = (bw - detail_w - 4 - 16) // 2
                    text(o, detail, detail_x, detail_y, 'caption', fg)
                    icon(o, 'check', detail_x + detail_w + 4, detail_y + (lh('caption') - 16) // 2, 16, fg)
                else:
                    text(o, detail, G, detail_y, 'caption', fg, width=bw - 2 * G, align='center')
                if g['ok']:
                    tap(o, lambda i=i: self.choose_slot(path, tool, i, close), S3)

        def refresh():
            nonlocal request_text
            present = path == self.start_file and any(f['path'] == path for f in self.moon.files)
            m = self.meta(path) if present else None
            rows = self.plan(path, m) if m is not None else []
            cur = next((r for r in rows if r['t'] == tool), None)
            if cur is None:
                self.close_overlay()
                return True
            want = cur['want']
            gates = self.gates()
            labels = slot_material_labels((want,), gates)
            heading = 'File needs · %s %s' % (color_name(cur['color']), labels[want] or 'filament')
            if heading != request_text:
                request.set_text(heading)
                request_text = heading
            args = gates, cur['g'], want, cur['color']
            return choices.update(args, draw_choices, *args, labels)

        self.overlay_update = refresh
        button(pnl, 24, 272, 592, 64, 'Close', 's2', cb=close)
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
        self.act('start', filename=p, ttg=ttg, what='Starting the print')

    def delete_file(self, p):
        if self.printing() and self.cur_file() == p:
            self.moon.notice = ('That file is printing right now.', True, time.monotonic())
            return
        self.moon.send('delete', path=p, what='Delete', done='Deleted %s' % short_name(p))
        self.overrides.pop(p, None)
        self.nav('files')

    def scr_filament(self):
        from ace_widget import AceWidget

        self.rail()
        x0, w = X0, CW
        self.topbar(x0, 'Filament')
        view = self.current
        feed_button = None
        root = view.root
        selection = None
        selectable = True

        def active():
            return lv.screen_active()._pointer == root._pointer

        def select_slot(i):
            if (not active() or self.guard(True) or self.printing() or
                    self.moon.busy.get('filament') is not None or self.sel_slot == i):
                return
            self.sel_slot = i
            self.render()

        def presented(_rect):
            # A deferred composite that lands after the user left Filament
            # draws on a hidden root, which raises no INVALIDATE_AREA. Bump the
            # FRESH revision so instant-nav recaptures before reuse. Synchronous
            # changes are counted by refresh_parts().
            if not active() and self.current is not view:
                view.snapshot_revision += 1

        def bind_bay(target, cb):
            target.set_style_radius(R_CTL, 0)
            tap(target, cb, TX, press_opa=46)

        ace = AceWidget(root, RAIL_W, TOP_Y + TOP_H, None, safe(lambda slot: select_slot(slot - 1)),
                        widget_event=widget_event, delete_widgets=delete_widgets, on_present=presented,
                        bind_target=bind_bay, warm=getattr(self, 'ace_warm_pack', None))
        view.snapshot_busy = lambda: ace.pending
        rows = []
        for i in range(4):
            row = Region(root, 488, 72 + i * 72, 296, 64, bg=S, r=R_CARD, outline=TX)
            row.obj.set_style_outline_opa(0, 0)
            tap(row.obj, lambda i=i: select_slot(i), S2, accept=lambda: selectable)
            rows.append(row)
        detail = Region(root, 120, 358, 400, 24)
        dryer_width = 264
        dryer_status = box(root, x0 + w - dryer_width, 357, dryer_width, 26)
        dryer_glyph = icon(dryer_status, 'dry', 0, 1, IC_S, TX3)
        dryer_label = text(dryer_status, '', 0, 1, 'caption', TX3, width=dryer_width, align='right')
        return_to_print = Region(root, 232, TOP_Y, 112, TOP_H)
        bw = (w - 2 * G) // 3
        feed = Region(root, x0, ACT_Y, 2 * bw + G, ACT_H)
        dry = Region(root, x0 + 2 * (bw + G), ACT_Y, bw, ACT_H)

        def draw_feed(parent, *args):
            nonlocal feed_button
            feed_button = self.filament_buttons(parent, *args)

        def draw_return(parent, recovery):
            if recovery:
                back = button(parent, 0, 0, 112, TOP_H, 'Back to print', t='caption', cb=self.back_to_print)
                back.set_style_pad_hor(0, 0)

        def refresh():
            nonlocal selection, selectable
            gs = self.gates()[:4]
            gs.extend({'ok': False, 'mat': '?', 'c': TXOFF} for _ in range(4 - len(gs)))
            act, printing = self.active_gate(), self.printing()
            running = self.pstate() == 'printing'
            state = self.st()
            loaded_slot = loaded_gate(state.get('mmu') or EMPTY)
            recovery, runout_slot, recovered = self.moon.runout_status(state)
            busy = self.moon.busy.get('filament')
            load = re.fullmatch(r'Loading slot ([1-4])', busy or '')
            loading = int(load[1]) - 1 if load else None
            selectable = not printing and busy is None
            slot = max(0, min(self.sel_slot, 3))
            if runout_slot is not None:
                slot = runout_slot
            elif printing and act is not None and act < 4 and gs[act]['ok']:
                slot = act
            elif loading is not None:
                slot = loading
            self.sel_slot = slot
            gate = gs[slot]
            ring = WARN if runout_slot is not None and not recovered else accent(gate['c']) if running and act == slot else TX
            colours = tuple(g['c'] if g['ok'] else None for g in gs)
            # The selection ring and the bay LED share one refresh.
            defer = active() and not ace.selection_only(colours, slot + 1)
            ace.set_interactive(selectable)
            pixels = ace.set_state(colours, slot + 1, accent(gate['c']) if loading == slot else ring, defer=defer)
            changed = pixels and not defer
            if selection != (slot, ring):
                if selection is not None and selection[0] != slot:
                    self.snapshot_widget_changing(rows[selection[0]].obj)
                    rows[selection[0]].obj.set_style_outline_opa(0, 0)
                self.snapshot_widget_changing(rows[slot].obj)
                rows[slot].obj.set_style_outline_color(lv_color(ring), 0)
                rows[slot].obj.set_style_outline_opa(255, 0)
                selection = slot, ring
                changed = True
            line, load_status = self.filament_message(gate, act == slot, running, busy, loading)
            if recovered:
                line = 'Slot %d loaded. Tap Resume.' % (slot + 1)
            elif runout_slot is not None and not busy:
                fmt = 'Slot %d · replacement spool present' if gate['ok'] else 'Slot %d ran out · insert a new spool'
                line = fmt % (slot + 1)
            elif recovery and not busy:
                line = 'Runout slot unavailable'
            for i, g in enumerate(gs):
                here = act == i
                status = ('Feeding' if here and running else
                          'Loaded' if loaded_slot == i and (not recovery or recovered) else 'Ready')
                if loading == i:
                    status = load_status
                ran_out = runout_slot == i and not recovered
                changed = rows[i].update((g, status, ran_out), self.filament_tile,
                                         i, g, status, ran_out, before=self.snapshot_widget_changing) or changed
            changed = detail.update(line, self.filament_detail, line,
                                    before=self.snapshot_widget_changing) or changed
            show_return = recovery and not recovered
            changed = return_to_print.update(show_return, draw_return, show_return,
                                             before=self.snapshot_widget_changing) or changed
            locked = printing and runout_slot is None
            can_load = gate['ok'] and (not printing and act != slot or
                                      recovery and not recovered and filament_allowed(state, slot, slot_hint=runout_slot))
            can_unload = act is not None and (not printing or recovery and
                                               filament_allowed(state, None, slot_hint=runout_slot))
            changed = feed.update((locked, busy, can_load, can_unload, gate['ok'], act, slot, recovered), draw_feed,
                                  bw, locked, busy, can_load, can_unload, gate['ok'], act, slot, recovered,
                                  before=self.snapshot_widget_changing) or changed
            drying = self.dryer()['on']
            dbusy = self.moon.busy.get('dryer')
            changed = dry.update((drying, dbusy, gs), self.dryer_button, bw, drying, dbusy) or changed
            return changed

        def live():
            if self.touching():  # rebuilding the Region under a finger can glitch a press
                return False
            if feed_button is not None:
                self.update_filament_progress(feed_button)
            d = self.dryer()
            status = 'Drying %d°' % d['target'] if d['on'] else 'Dryer off'
            if d['on']:
                ds = self.dry_started
                if d['left'] > 0:
                    status += ' · %s left' % dur(d['left'] * 60)
                elif ds and (left := ds[1] * 60 - (time.time() - ds[0])) > 0:
                    status += ' · %s left' % dur(left)
            if self.cache.get('dryer_caption') != status:
                self.setx('dryer_caption', dryer_label, status)
                x = max(G + IC_S, dryer_width - measure(status, 'caption'))
                if dryer_label.get_x() != x:
                    self.snapshot_widget_changing(dryer_label)
                    dryer_label.set_x(x)
                    dryer_label.set_width(dryer_width - x)
                if dryer_glyph.get_x() != x - G - IC_S:
                    self.snapshot_widget_changing(dryer_glyph)
                    dryer_glyph.set_x(x - G - IC_S)
            if self.cache.get('dryer_on') != d['on']:
                self.cache['dryer_on'] = d['on']
                color = HEAT if d['on'] else TX3
                self.snapshot_widget_changing(dryer_glyph)
                recolor(dryer_glyph, color)
                self.snapshot_widget_changing(dryer_label)
                dryer_label.set_style_text_color(lv_color(color), 0)

        view.parts.append(refresh)
        view.upd.append(live)

    def update_filament_progress(self, button):
        st = self.st()
        action = None if st.get('stale') else (st.get('mmu') or {}).get('action')
        temp, target = self.heater('extruder')
        if action == 'Heating':
            line = 'Heating nozzle · %d°' % round(temp)
            value = .5 * self.thermal_progress('filament', 'extruder', temp, target) if target else 0
        elif action in ('Loading', 'Loading Ext', 'Unloading', 'Unloading Ext'):
            line = 'Feeding…' if action.startswith('Loading') else 'Retracting…'
            value = 0
        else:
            value, line = 0, 'Waiting for the printer…'
        self.setx('filament_phase', button.subtitle, line)
        self.heat_underline(button, line.startswith('Heating'))
        button.busy_progress(value, self.snapshot_widget_changing)

    def filament_tile(self, parent, i, g, status, runout):
        loaded = g['ok']
        if runout and not loaded:
            box(parent, 12, 12, 40, 40, r=CIRCLE, border=WARN, bw=3)
        else:
            spool(parent, 12, 12, 40, g['c'], empty=not loaded, surface=S)
        material = material_name(g['mat']) if loaded else 'Empty'
        caption = color_name(g['c']) if loaded else 'ran out' if runout else 'put a spool in'
        status = status if loaded else ''
        accented = status in ('Feeding', 'Loaded')
        fg = accent(g['c']) if accented else HEAT if status == 'Heating…' else TX if status in ('Loading…', 'Feeding…') else TX3
        dot = status == 'Feeding' and fg == SILVER
        status_width = measure(status, 'label') + (18 if dot else 0)
        status_x = 284 - status_width
        text(parent, material, 64, 9, 'body_s', TX if loaded else TX3, width=status_x - 64 - (G if status else 0))
        text(parent, 'Slot %d · %s' % (i + 1, caption), 64, 9 + lh('body_s'), 'caption',
             WARN if runout else TX2 if loaded else TX3, width=220)
        if status:
            y = ty(9 + lh('body_s') / 2, 'label')
            if dot:
                self.feeding_label(parent, status_x, y, status_width, g['c'])
            else:
                text(parent, status, status_x, y, 'label', fg, width=status_width, align='right')

    def filament_message(self, gate, here, printing, busy, loading):
        if busy:
            temp, target = self.heater('extruder')
            if target and temp < target - 3:
                return 'Heating the nozzle · %d° → %d°' % (round(temp), round(target)), 'Heating…'
            if target or temp >= 170:
                return ('Feeding…' if loading is not None else 'Retracting…'), 'Feeding…'
            return 'Waiting for the nozzle…', 'Loading…'
        if not gate['ok']:
            return 'Put a spool in to load it.', None
        line = ('Feeding' if printing else 'In the toolhead') if here else 'In the ACE, ready to load'
        return line, None

    def filament_detail(self, parent, line):
        text(parent, line, 0, 0, 'caption', TX2, width=400)

    def filament_buttons(self, parent, bw, locked, busy, can_load, can_unload, loaded, active, slot, recovered):
        if locked:
            button(parent, 0, 0, 2 * bw + G, ACT_H, 'Load / unload', 'dim', 'load', sub='after the print')
        elif busy:
            return button(parent, 0, 0, 2 * bw + G, ACT_H, busy + '\u2026', 'busy', sub='this can take a minute or two')
        else:
            if recovered:
                button(parent, 0, 0, bw, ACT_H, 'Back to print', 'pri', cb=self.back_to_print)
            elif not can_load:
                button(parent, 0, 0, bw, ACT_H, 'Load', 'dim', 'load',
                       sub='already loaded' if loaded else 'slot is empty')
            else:
                swap = active is not None and active != slot
                title = 'Load slot %d' % (slot + 1) if swap else 'Load'
                sub = 'Slot %d out first' % (active + 1) if swap else 'heats nozzle'
                button(parent, 0, 0, bw, ACT_H, title, 'pri', 'load', sub=sub, cb=lambda: self.filament_op(slot))
            if not can_unload:
                button(parent, bw + G, 0, bw, ACT_H, 'Unload', 'dim', 'unload',
                       sub='nothing loaded' if active is None else 'other slot loaded')
            else:
                button(parent, bw + G, 0, bw, ACT_H, 'Unload', 'n', 'unload', sub='slot %d to the ACE' % (active + 1),
                       cb=lambda: self.filament_op(None))

    def dryer_button(self, parent, bw, drying, busy):
        if busy:
            button(parent, 0, 0, bw, ACT_H, 'Starting…' if busy.startswith('Starting') else 'Stopping…', 'busy')
        elif drying:
            button(parent, 0, 0, bw, ACT_H, 'Stop drying', 'n', 'dry', cb=lambda: self.dry(False))
        else:
            temp, _ = self.dry_temp()
            button(parent, 0, 0, bw, ACT_H, 'Dry 4 h', 'n', 'dry', sub='Dry all at %d°' % temp,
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
            command = self.moon.send('dryer', on=True, script='MMU_DRYER_START UNIT=0 DURATION=240 TEMP=%d' % temp,
                                     tag='dryer', what='Starting the dryer', done='Dryer on · %d° for 4 h' % temp)
        else:
            command = self.moon.send('dryer', on=False, script='MMU_DRYER_STOP UNIT=0', tag='dryer',
                                     what='Stopping the dryer', done='Dryer stopped')
        if command is not None:
            self.dry_command = command
            self.render()

    def filament_op(self, gate):
        state = self.moon.state
        recovery, slot = paused_runout(state, slot_hint=getattr(self.moon, 'runout_slot', None))
        if (not state.get('online') or not filament_allowed(state, gate, slot_hint=slot) or
                self.moon.busy.get('filament') or
                (recovery and self.pending_kind())):
            return
        if 'target' not in (self.st().get('extruder') or {}):
            return
        _, tt = self.heater('extruder')
        tt = self.requested_target('extruder', tt)
        what = ('Loading slot %d' % (gate + 1)) if gate is not None else 'Unloading'
        # it heats the nozzle by itself; if the nozzle was off, turn it off again afterwards
        self.update_priority(command_pending=True)
        self.heat_progress.pop(('filament', 'extruder'), None)
        self.moon.send('filament', gate=gate, cool=not tt and not recovery, recovering=recovery, tag='filament', what=what,
                       done=('Slot %d loaded' % (gate + 1)) if gate is not None else 'Filament unloaded')
        self.render()

    def scr_controls(self):
        self.rail()
        x0, w = X0, CW
        self.topbar(x0, 'Controls')
        tabs = controls_tabs(self.scr, lambda k: (setattr(self, 'ctl_tab', k), self.render()), tap)

        height = H - 136
        viewport = scroll_clip(self.scr, x0, 136, w, height)
        heat = box(viewport, 0, 0, w, height)
        move = Region(viewport, 0, 0, w, height)
        lists = {'heat': ScrollSurface(viewport, heat, 'y', height),
                 'move': ScrollSurface(viewport, move.obj, 'y', height)}
        view = self.current
        note = text(self.scr, '', X0 + 368, BODY_Y + 1, 'caption', TX3, width=w - 368, lines=2)
        self.controls_heat(heat, w, note)
        shown = None

        def refresh():
            nonlocal shown
            changed = shown != self.ctl_tab
            if changed:
                if shown is not None:
                    outgoing = lists[shown]
                    MOTION.stop(outgoing.content)
                    outgoing.release(MOTION, 0, False)
                shown = self.ctl_tab
                view.list_scroll = lists[shown]
                for name, (b, glyph, label) in tabs.items():
                    on = name == shown
                    set_fill(b, S3 if on else S)
                    color = TX if on else TX3
                    recolor(glyph, color)
                    label.set_style_text_color(lv.color_hex(color), 0)
                if shown == 'heat':
                    heat.remove_flag(lv.OBJ_FLAG.HIDDEN)
                    move.obj.add_flag(lv.OBJ_FLAG.HIDDEN)
                else:
                    heat.add_flag(lv.OBJ_FLAG.HIDDEN)
                    move.obj.remove_flag(lv.OBJ_FLAG.HIDDEN)
            if shown == 'move':
                printing, busy = self.printing(), bool(self.moon.busy.get('move'))
                homed = self.homed() if not printing and not busy else ''
                pending = tuple(key for key in ('motors_off', *(('jog', axis, step)
                                for axis in homed.upper() for step in (-10, -1, 1, 10)))
                                if self.moon.command(key))
                changed = move.update((printing, busy, homed, pending),
                                      self.controls_move, w, printing, busy, homed, pending) or changed
            return changed

        self.current.parts.append(refresh)

    def controls_heat(self, parent, w, note):
        rows = [('extruder', 'Nozzle', [('Off', 0), ('PLA 220', 220), ('PETG 250', 250)], 'M104 S%d', 300),
                ('heater_bed', 'Bed', [('Off', 0), ('PLA 60', 60), ('PETG 80', 80)], 'M140 S%d', 110)]
        presets = []
        steppers = []
        for k, (obj, name, pre, cmd, cap) in enumerate(rows):
            y = k * 176
            text(parent, name, 0, y, 'title')
            cur = text(parent, '', 0, y + lh('title'), 'display', width=144)
            stl = text(parent, '', 0, y + lh('title') + lh('display'), 'caption', TX2, width=200)
            rx, rw = 224, w - 224
            steppers.append((Region(parent, rx, y, 72, 72), obj, cmd, -5, cap))
            text(parent, 'TARGET', rx + 80, y + 4, 'label', TX3, width=rw - 160, align='center', ls=1)
            tg = text(parent, '', rx + 80, y + 26, 'headline', width=rw - 160, align='center')
            steppers.append((Region(parent, rx + rw - 72, y, 72, 72), obj, cmd, 5, cap))
            presets.append((Region(parent, rx, y + 80, rw, 72), obj, pre, cmd))
            ck, tk, sk = 'c%d' % k, 't%d' % k, 's%d' % k
            sample = {}

            def live(obj=obj, cur=cur, stl=stl, tg=tg, ck=ck, tk=tk, sk=sk, sample=sample):
                if self.ctl_tab != 'heat':
                    return
                t, tt = self.heater(obj)
                self.set_formatted(ck, cur, round(t), '%d°')
                if tt:
                    self.set_formatted(tk, tg, int(tt), '%d°')
                else:
                    self.setx(tk, tg, 'Off')
                state = 'Heater off' if not tt else ('Holding' if abs(t - tt) < 3 else ('Heating' if t < tt else 'Cooling'))
                line = state
                if state == 'Heating':
                    now = time.monotonic()
                    if not sample or tt != sample['target']:
                        sample.update(target=tt, time=now, temp=t, rate=0)
                    elif now - sample['time'] >= 8:
                        rise = t - sample['temp']
                        sample.update(time=now, temp=t, rate=rise / (now - sample['time']) if rise >= 2 else 0)
                    if sample['rate']:
                        minutes = (tt - t) / sample['rate'] / 60
                        if minutes < 100:
                            line += ' · %s min' % ('<1' if minutes < 1 else round(minutes))
                else:
                    sample.clear()
                if self.cache.get(sk) != line:
                    self.setx(sk, stl, line)
                    stl.set_style_text_color(lv.color_hex(
                        HEAT if state == 'Heating' else TX3 if state == 'Heater off' else TX2), 0)
            self.upd.append(live)
            self.current.rail_labels.append(live)

        box(parent, 0, 164, w, HAIR, bg=S2)
        def draw_stepper(parent, obj, cmd, delta, cap, pending):
            label = '…' if pending else '−' if delta < 0 else '+'
            button(parent, 0, 0, 72, 72, label,
                   cb=lambda: self.bump(obj, cmd, delta, cap), t='headline')

        def refresh():
            printing = self.printing()
            self.setx('controls_preset_hint', note, 'Printing locks presets\n−/+ still work'
                      if self.ctl_tab == 'heat' and printing else '')
            if self.ctl_tab != 'heat':
                return False
            changed = False
            for region, obj, cmd, delta, cap in steppers:
                step = self.temperature_steps.get((obj, delta))
                pending = step is not None and not step.finished
                changed = region.update(pending, draw_stepper, obj, cmd, delta, cap, pending) or changed
            for region, obj, pre, cmd in presets:
                latest = self.moon.command(('temperature', obj))
                pending = tuple(latest is not None and latest.value == v for _, v in pre)
                changed = region.update((printing, pending), self.controls_presets,
                                        (rw - 16) // 3, printing, obj, pre, cmd, pending) or changed
            return changed

        self.current.parts.append(refresh)

    def controls_presets(self, parent, w, printing, obj, presets, cmd, pending):
        for j, ((lab, v), waiting) in enumerate(zip(presets, pending)):
            button(parent, j * (w + 8), 0, w, 64, lab, 'busy' if waiting else 'dim' if printing else 'n',
                   sub='Sending…' if waiting else None, size=18,
                   cb=lambda v=v: self.set_target(obj, cmd, v) if not self.printing() else None)

    def set_target(self, obj, cmd, v, step=None):
        self.update_priority(command_pending=True)
        command = self.moon.send('gcode', key=('temperature', obj), intent=v, script=cmd % v, what='Temperature')
        if command is not None:
            self.targets[obj] = v, command
            if step is not None:
                self.temperature_steps[obj, step] = command
            self.render()

    def bump(self, obj, cmd, d, cap):
        if obj not in self.targets and 'target' not in (self.st().get(obj) or {}):
            return
        _, tt = self.heater(obj)
        tt = self.requested_target(obj, tt)
        if tt <= 0:
            if d < 0:
                return            # "−" at Off does nothing
            tt = 200 if obj == 'extruder' else 55
        else:
            tt = max(0, tt + d)
            if tt < (170 if obj == 'extruder' else 40) and d < 0:
                tt = 0 if not self.printing() else tt + -d   # stepping below a useful temp means Off (never mid-print)
        self.set_target(obj, cmd, int(min(tt, cap)), step=d)

    def controls_move(self, parent, w, printing, busy, homed, pending):
        if busy and not printing:
            text(parent, 'Homing…', 0, 28, 'title')
            text(parent, 'Wait for homing to finish before moving the printer.', 0, 60, 'caption', TX2, width=w)
            return
        bw = (w - 16) // 3
        home = button(parent, 0, 4, bw, 72, 'Home all', 'dim' if printing else 'n' if homed else 'pri',
                      IC['home'], sub='X Y Z', cb=None if printing else lambda: self.move_command(
                          script='G28', timeout=180, long=True, tag='move', what='Homing', done='Homed'))
        hint = outline_flash(home) if not printing and homed != 'xyz' else None
        motors = not printing and 'motors_off' in pending
        button(parent, bw + 8, 4, bw, 72, 'Disabling…' if motors else 'Motors off',
               'dim' if printing else 'busy' if motors else 'n', IC['power'],
               cb=None if printing else lambda: self.move_command(
                   key='motors_off', script='M84', what='Motors off', done='Motors off'))
        move_status(parent, 2 * (bw + 8) + 6, bw, printing, homed)
        for i, (ax, lab, feed) in enumerate((('X', 'X', 6000), ('Y', 'Y', 6000), ('Z', 'Z · Bed', 600))):
            y = 88 + i * 84
            enabled = not printing and ax.lower() in homed
            text(parent, lab, 0, y + ty(36, 'title'), 'title', TX if enabled else TX3, width=96)
            sw = (w - 108 - 24) // 4
            for j, s in enumerate((-10, -1, 1, 10)):
                label = ('%+d' % s).replace('-', '\u2212')
                direction = ('Bed up' if s < 0 else 'Bed down') if ax == 'Z' else None
                x = 108 + j * (sw + 8)
                if enabled:
                    key = ('jog', ax, s)
                    moving = key in pending
                    jog = button(parent, x, y, sw, 72, label, 'busy' if moving else 'n', size=22,
                                 sub='Moving…' if moving else direction,
                                 cb=lambda ax=ax, s=s, feed=feed, key=key: self.move_command(
                                     ax, key=key, scripts=['G91', 'G1 %s%d F%d' % (ax, s, feed)],
                                     after=['G90'], tag='jog', what='Move'))
                    if moving:
                        tap(jog, self.show_jog_busy)
                else:
                    tile = button(parent, x, y, sw, 72, label, 'dim', size=22, sub=direction)
                    action = None if printing else self.show_jog_busy if self.moon.busy.get('jog') else hint
                    if action is not None:
                        tap(tile, action)

    def move_command(self, axis=None, **command):
        homing = self.moon.busy.get('move')
        if axis is not None and (homing or self.moon.busy.get('jog')):
            self.show_jog_busy()
        elif not self.printing() and not homing and (axis is None or axis.lower() in self.homed()):
            self.update_priority(command_pending=True)
            if self.moon.send('gcode', **command) is None and axis is not None:
                self.show_jog_busy()

    def show_jog_busy(self):
        self.moon.notice = ('Wait for the move to finish', False, time.monotonic())
        self.moon.notify()

    def scr_settings(self):
        self.rail()
        self.topbar(X0, 'Settings')
        self.moon.request_versions()
        try:
            from moon import GCODES
            storage = '%.1f GB free' % (shutil.disk_usage(GCODES).free / 10**9)
        except OSError:
            storage = 'Unavailable'
        dim_after = '%d min' % (DIM_AFTER // 60) if DIM_AFTER % 60 == 0 else '%d s' % DIM_AFTER
        cw = (CW - G) // 2
        height = ACT_Y - BODY_Y - G
        viewport = scroll_clip(self.scr, X0, BODY_Y, CW, height)
        content = box(viewport, 0, 0, CW, height)
        self.current.list_scroll = ScrollSurface(viewport, content, 'y', height)
        wifi = mount_wifi(self, content, cw, Region, tap, button)
        ace = Region(content, cw + G, 0, cw, 76)
        self.settings_row(content, 0, 84, cw, 'storage', 'Storage', storage)
        self.settings_row(content, cw + G, 84, cw, 'stock', 'Screen', 'Dims after ' + dim_after)
        fw = self.settings_row(content, 0, 168, cw, 'info', 'Kobra S1 Combo', '')
        rk = self.settings_row(content, cw + G, 168, cw, 'layers', 'Rinkhals', '')
        text(self.scr, 'Stock screen opens the Anycubic interface for Wi-Fi setup.',
             X0, 352, 'caption', TX3, width=CW)
        bw = (CW - 2 * G) // 3
        button(self.scr, X0, ACT_Y, bw, ACT_H, 'Restart screen', 'n', 'restart', cb=lambda: self.hard_exit(3))
        system = Region(self.scr, X0 + bw + G, ACT_Y, 2 * bw + G, ACT_H)

        def refresh():
            changed = wifi()
            gates = self.gates()
            n, loaded = len(gates), sum(g['ok'] for g in gates)
            changed = ace.update((n, loaded), self.settings_row, 0, 0, cw, 'spool', 'ACE Pro',
                                 '%d slots · %d loaded' % (n, loaded)) or changed
            printing = self.printing()
            changed = refresh_versions(self, fw, rk, cw - 68) or changed
            return system.update(printing, self.settings_actions, bw, printing) or changed

        self.current.parts.append(refresh)

    def settings_row(self, parent, x, y, w, ic, title, detail):
        o = box(parent, x, y, w, 76, r=R_CARD, border=S2, bw=HAIR)
        icon(o, ic, 16, (76 - IC_S) // 2, IC_S, TX3)
        top = (76 - lh('body_s') - lh('caption')) // 2
        text(o, title, 16 + IC_S + 12, top, 'body_s', width=w - 68)
        return text(o, detail, 16 + IC_S + 12, top + lh('body_s'), 'caption', TX2, width=w - 68)

    def settings_actions(self, parent, bw, printing):
        stock_width = bw + 48
        if printing:
            button(parent, 0, 0, stock_width, ACT_H, 'Stock screen', 'dim', sub='Wait for print to end')
            button(parent, stock_width + G, 0, bw - 48, ACT_H, 'Reboot', 'dim', 'power', sub='after the print')
        else:
            button(parent, 0, 0, stock_width, ACT_H, 'Stock screen', 'dng', sub='Hold 1 s · restarts printer', hold_tip=None,
                   on_hold=self.to_stock)
            button(parent, stock_width + G, 0, bw - 48, ACT_H, 'Reboot', 'dng', 'power', sub='Hold 1 s', hold_tip=None,
                   on_hold=self.reboot)

    def to_stock(self):
        self.system_reboot('stock')

    def reboot(self):
        self.system_reboot('normal')

    def system_reboot(self, mode):
        if self.reboot_pending:
            return
        state = self.st()
        if self.printing():
            reason = 'Wait for the print to end'
        elif not state.get('online') or state.get('stale'):
            reason = 'Printer status is unavailable'
        elif any(tag in self.moon.busy for tag in ('start', 'filament', 'dryer', 'move')):
            reason = 'Wait for the printer operation to finish'
        else:
            reason = None
        if reason:
            self.moon.notice = (reason, True, time.monotonic())
            self.ui_wake.notify()
            return
        import subprocess
        from threading import Thread

        def checked():
            try:
                child = subprocess.run([sys.executable, os.path.join(HERE, 'reboot_guard.py'),
                                        'reboot', mode, str(os.getpid())], capture_output=True, text=True)
                if child.returncode:
                    notice = child.stderr.strip().removeprefix('Reboot blocked: ') or 'Reboot blocked'
                    self.moon.notice = (notice, True, time.monotonic())
                    self.ui_wake.notify()
            except OSError:
                log.exception('Could not start reboot check')
                self.moon.notice = ('Could not check printer status', True, time.monotonic())
                self.ui_wake.notify()
            finally:
                self.reboot_pending = False

        self.reboot_pending = True
        Thread(target=checked, daemon=True).start()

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
        return self.print_eta_readout()[0]

    def print_eta_readout(self, p=None, wall=None):
        st = self.st()
        ps = st.get('print_stats') or {}
        el = num(ps.get('print_duration'))
        if p is None:
            p = self.progress()
        est = num((self.meta(self.cur_file()) or {}).get('time'))
        if est and p > 0:
            ratio = min(2.0, max(.5, el / (est * p))) if p > .05 and el > 60 else 1.0
            left = est * (1 - p) * ratio
        elif p > .02:
            left = el / p * (1 - p)
        else:
            left = est - el if est else 0
        return self.print_eta.update(self.print_seq, (el, p, est), left, ps.get('state') == 'paused',
                                     time.monotonic(), time.time() if wall is None else wall)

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

    def thermal_progress(self, scope, heater, temp, target):
        key = (scope, heater)
        previous, origin = self.heat_progress.get(key, (None, temp))
        if previous != target:
            self.heat_progress[key] = (target, temp)
            origin = temp
        return (temp - origin) / (target - origin) if target > origin else 1

    def heating_step(self):
        bed, bed_target = self.heater('heater_bed')
        nozzle, nozzle_target = self.heater('extruder')
        bed_gap = bed_target - bed if bed_target > 0 else 0
        nozzle_gap = nozzle_target - nozzle if nozzle_target > 0 else 0
        if max(bed_gap, nozzle_gap) <= 3:
            self.heating_heater = None
            return None
        heater = 'bed' if bed_gap >= nozzle_gap else 'nozzle'
        if min(bed_gap, nozzle_gap) > 3 and 0 < abs(bed_gap - nozzle_gap) < 3:
            heater = self.heating_heater or heater
        self.heating_heater = heater
        if heater == 'bed':
            return heater, round(bed), round(bed_target)
        return heater, round(nozzle), round(nozzle_target)

    def update_starting_button(self, button):
        state = self.st()
        heat = None if state.get('stale') else self.heating_step()
        step, line, progress = 'Starting…', 'Waiting for the printer', 0
        if heat:
            name, current, goal = heat
            temp, target = self.heater('heater_bed' if name == 'bed' else 'extruder')
            progress = min(.95, self.thermal_progress('start', name, temp, target))
            step, line = 'Heating ' + name, '%d° → %d°' % (current, goal)
        elif not state.get('stale'):
            action = (state.get('mmu') or EMPTY).get('action') or ''
            message = (state.get('display_status') or EMPTY).get('message') or ''
            if action in ('Loading', 'Loading Ext') or re.search(r'\bloading filament\b', message, re.I):
                step = 'Loading filament'
            elif re.search(r'\b(?:leveling|levelling|bed mesh|probing)\b', message, re.I):
                step = 'Leveling'
            elif any(scope == 'start' for scope, _ in self.heat_progress):
                step = 'Preparing print'
        self.setx('start_label', button.title, step)
        self.setx('start_step', button.subtitle, line)
        self.heat_underline(button, bool(heat))
        progress = max(self.cache.get('start_progress', 0), progress)
        self.cache['start_progress'] = progress
        button.busy_progress(progress, self.snapshot_widget_changing)

    def heat_underline(self, button, heating):
        if getattr(button, 'heating', False) != heating:
            button.heating = heating
            color = HEAT if heating else TX3
            self.snapshot_widget_changing(button.subtitle)
            button.subtitle.set_style_text_color(lv_color(HEAT if heating else TX2), 0)
            for part in button.busy_fill.parts:
                self.snapshot_widget_changing(part)
                set_fill(part, color)

    def back_to_print(self):
        self.browse = False
        self.render()

    def menu_pill(self, x, y):
        pill(self.scr, x, y, 120, 'Menu', IC['menu'], cb=lambda: (setattr(self, 'browse', True), setattr(self, 'tab', 'home'), self.render()))

    def scr_print(self):
        view = self.current
        self.topbar(FX, left=self.menu_pill, full=True)
        title = Region(self.scr, FX, BODY_Y, 480, 24)
        readout, tint_readout = hero_readout(self.scr, TX)
        run_sub = text(self.scr, '', FX, 236, 'body', TX2, width=496)
        pause_sub = text(self.scr, '', FX, 224, 'body', WARN, width=496, lines=3)
        pause_sub.set_long_mode(lv.LABEL_LONG_MODE.CLIP)
        pause_sub.add_flag(lv.OBJ_FLAG.HIDDEN)
        thumb = Region(self.scr, 528, BODY_Y, 256, 136)
        text(self.scr, 'FILAMENT', 528, 216, 'label', TX3, ls=1)
        filament = Region(self.scr, 528, 216 + lh('label') + 8, 256, 56)
        lay = text(self.scr, '', FX, 304, 'body', TX2, width=400)
        fan = text(self.scr, '', FX + 400, 304, 'body', TX2, width=140, align='right')
        pct = text(self.scr, '', W - M - 200, 304, 'body_s', TX, width=200, align='right')
        fill, move_bar = bar(self.scr, FX, 340, FW, 16, SILVER,
                             visible=lambda: self.live_motion_visible(view))
        primary = Region(self.scr, FX, ACT_Y, 240, ACT_H)
        feed = Region(self.scr, 264, ACT_Y, 176, ACT_H)
        tune = button(self.scr, 448, ACT_Y, 160, ACT_H, 'Tune', 'n', 'tune', sub='100%', cb=self.tune)
        tune.subtitle.set_size(print_tune.CAPTION_WIDTH, lh('caption'))
        tune.subtitle.set_long_mode(lv.LABEL_LONG_MODE.DOTS)
        stop = Region(self.scr, 616, ACT_Y, 168, ACT_H)
        paused, color = False, SILVER
        eta_minute = eta_wall_minute = None
        eta = ''
        bar_phase = None

        def draw_thumb(parent, metadata):
            thumb_box(parent, 0, 0, 256, 136, metadata, r=R_CARD, outside=BG)

        def refresh():
            nonlocal paused, color
            fn = self.cur_file()
            metadata = self.meta(fn)
            now_paused = self.pstate() == 'paused'
            pk = self.frame_pending
            fc = self._feed_color()
            starting, heating = self.print_phase()
            warming = bool(starting and heating)
            acc = WARN if now_paused else HEAT if warming else SILVER
            g, slots = self.active_gate(), self.gates()
            slot = slots[g] if g is not None and g < len(slots) and slots[g]['ok'] else None
            phase_changed = now_paused != paused
            swap = self.surfaces if phase_changed else None
            if phase_changed:
                self.surfaces.clear_copies()
            changed = title.update((fn, now_paused, acc), self.print_title, fn, now_paused, acc,
                                   motion=swap)
            changed = thumb.update((fn, thumbnail_key(metadata), metadata is not None),
                                   draw_thumb, metadata) or changed
            if phase_changed:
                paused = now_paused
                tint_readout(TX3 if paused else TX)
                visible, hidden = (pause_sub, run_sub) if paused else (run_sub, pause_sub)
                old = self.surfaces.capture(hidden)
                visible.remove_flag(lv.OBJ_FLAG.HIDDEN)
                hidden.add_flag(lv.OBJ_FLAG.HIDDEN)
                self.surfaces.crossfade(old, self.scr)
            if color != acc:
                for part in fill.parts:
                    set_fill(part, acc)
                color = acc
            state = self.st()
            runout, runout_slot, recovered = self.moon.runout_status(state)
            moving = paused and self.moon.filament_moving(state)
            needs_spool = runout and (moving or not recovered)
            replacement = needs_spool and not moving and gate_has_spool(state.get('mmu') or EMPTY, runout_slot)
            phase = 'Heating' if warming else 'Preparing' if starting else ''
            warning = self.resume_warning
            args = (g, slot, fc, now_paused, needs_spool, runout_slot, phase, replacement,
                    runout and moving, warning[0] if warning else None)
            changed = filament.update(args, self.print_filament, *args, motion=swap) or changed
            lock = ('load a spool first' if runout_slot is not None else 'check the ACE slot') if needs_spool else None
            if moving:
                lock = 'filament moving'
            runout_hold = self.moon.runout_token if needs_spool and not moving else None
            if state.get('stale'):  # Unknown printer status: no Resume, including the runout hold.
                lock, runout_hold = 'waiting for status', None
            args = pk, paused, lock, runout_slot, runout_hold, replacement
            changed = primary.update(args, self.print_primary, pk, paused, lock, runout_hold, motion=swap) or changed
            args = g, fc, needs_spool, runout_slot, replacement, runout and moving
            changed = feed.update(args, self.print_feed_button, *args, motion=swap) or changed
            changed = stop.update(pk == 'cancel', self.print_stop, pk == 'cancel') or changed
            return changed

        def live():
            nonlocal eta_minute, eta_wall_minute, eta, bar_phase
            st = self.st()
            ps = st.get('print_stats') or {}
            p = self.progress()
            info = ps.get('info') or {}
            cl, tl_ = int(num(info.get('current_layer'))), int(num(info.get('total_layer')))
            starting, heating = self.print_phase(p)
            warm = bool(starting and heating)
            finishing = print_finishing(ps.get('state'), p)
            overline = 'HEATING' if warm else 'STARTING' if starting else 'PAUSED' if paused else 'PRINTING'
            if self.cache.get('print_overline') != overline:
                self.setx('print_overline', title.obj.get_child(0), overline)
            if starting:
                if heating:
                    name, actual, target = heating
                    readout('%d°' % target)
                    sub = 'Heating %s · %d° → %d°' % (name, actual, target)
                else:
                    readout('Starting')
                    sub = 'Leveling and loading filament'
            elif finishing:
                readout('Finishing')
                sub = 'Waiting for completion'
            else:
                wall = time.time()
                left, minute = self.print_eta_readout(p, wall)
                readout(dur(left))
                if paused:
                    reason = self.pause_reason().replace("'", '\u2019')
                    runout, slot, recovered = self.moon.runout_status(st)
                    if runout and self.moon.filament_moving(st):
                        reason = 'Filament moving. Wait for the ACE to finish.'
                    elif recovered:
                        reason = 'Slot %d loaded. Tap Resume.' % (slot + 1)
                    elif runout and gate_has_spool(st.get('mmu') or EMPTY, slot):
                        reason = 'New spool found in slot %d.\nTap Filament, then Load.' % (slot + 1)
                    elif runout:
                        first = 'Slot %d ran out of filament.' % (slot + 1) if slot is not None else 'The filament ran out.'
                        reason = first + '\nLoad a new spool on the Filament screen,\nthen tap Resume.'
                    elif self.paused_by_user or reason.lower().rstrip('.') in ('paused on the screen', 'print paused from the screen'):
                        reason = 'Paused by you · time left after you resume'
                    if self.cache.get('pause_reason') != reason:
                        self.cache['pause_reason'] = reason
                        lines = fit_lines(status_lines(reason or 'Time left after you resume'), 496,
                                          lambda value: measure(value, 'body'), 3)
                        self.setx('pause_sub', pause_sub, '\n'.join(lines))
                else:
                    wall_minute = int(wall // 60)
                    if minute != eta_minute or wall_minute != eta_wall_minute:
                        eta_minute, eta_wall_minute = minute, wall_minute
                        eta = finish_caption(minute, wall)
                    sub = eta
            if not paused:
                if self.cache.get('print_heating') != warm:
                    self.cache['print_heating'] = warm
                    run_sub.set_style_text_color(lv_color(HEAT if warm else TX2), 0)
                self.setx('run_sub', run_sub, sub)
            if warm:
                self.setx('layers', lay, 'Bed heat-up' if name == 'bed' else 'Nozzle heat-up')
            elif tl_:
                pair = self.cache.get('layers')
                if not isinstance(pair, tuple) or pair[0] != cl or pair[1] != tl_:
                    self.set_formatted('layers', lay, (cl, tl_), 'Layer %d / %d')
            else:
                self.setx('layers', lay, 'Preparing…' if starting else '')
            fan_speed = (st.get('fan') or EMPTY).get('speed')
            if fan_speed is None:
                self.setx('part_fan', fan, '')
            else:
                self.set_formatted('part_fan', fan, round(100 * num(fan_speed)), 'Fan %d%%')
            if warm:
                p = max(0, min(1, actual / target)) if target > 0 else 0
            self.set_formatted('pct', pct, heat_percent(p) if warm else print_percent(p), '%d%%')
            sf = num((st.get('gcode_move') or {}).get('speed_factor'), 1.0) or 1.0
            percent = round(sf * 100)
            setting = any(self.moon.command(('speed', v)) for v in SPEED_PRESETS)
            self.setx('tune_speed', tune.subtitle, print_tune.speed_caption(percent, setting))
            phase = self.print_seq, starting, name if warm else None, paused, finishing
            # Keep the temperature readout and its bar in the same LEAN refresh during warm-up.
            lean_heating = warm and self.printmode.lean
            move_bar(p, snap=phase != bar_phase or paused or lean_heating)
            bar_phase = phase

        self.current.parts.append(refresh)
        self.upd.append(live)

    def print_phase(self, p=None):
        stats = self.st().get('print_stats') or {}
        info = stats.get('info') or {}
        heat = self.heating_step()
        return (stats.get('state') == 'printing' and not num(info.get('current_layer'))
                and (self.progress() if p is None else p) < .01 and
                (bool(num(info.get('total_layer'))) or heat is not None or num(stats.get('print_duration')) < 240)), heat

    def print_title(self, parent, fn, paused, color):
        self.cache.pop('print_overline', None)
        text(parent, 'PAUSED' if paused else 'PRINTING', 0, 0, 'label', color, ls=1)
        x = 132 - FX
        name_text(parent, short_name(fn), x, 0, 'label', 480 - x, 1, TX2)

    def print_filament(self, parent, gate, slot, color, paused, runout, empty_slot, phase, replacement, moving,
                       warning_slot):
        if runout or warning_slot is not None:
            box(parent, 0, 0, 56, 56, r=CIRCLE, border=WARN, bw=3)
            caption = 'Slot %d · ran out' % (empty_slot + 1) if empty_slot is not None else 'Load a new spool'
            title = 'Out of filament'
            if moving:
                title = 'ACE busy'
                caption = 'Slot %d' % (empty_slot + 1) if empty_slot is not None else 'ACE Pro'
            elif replacement:
                title = 'Spool present'
                caption = 'Slot %d · not loaded' % (empty_slot + 1)
            if warning_slot is not None:
                caption = 'Slot %d · still empty' % (warning_slot + 1)
            text(parent, title, 72, 2, 'body_s', width=184)
            text(parent, caption, 72, 2 + lh('title'), 'caption', WARN)
        elif slot:
            spool(parent, 0, 0, 56, slot['c'])
            text(parent, '%s · %s' % (color_name(slot['c']), material_name(slot['mat'])), 72, 2, 'body_s', width=184)
            slot_name = 'Slot %d' % (gate + 1)
            y = 2 + lh('title')
            text(parent, slot_name, 72, y, 'caption', TX2)
            if phase:
                text(parent, phase, 72 + measure(slot_name, 'caption') + G, y, 'caption',
                     HEAT if phase == 'Heating' else TX2)
            elif not paused:
                offset = 72 + measure(slot_name, 'caption') + G
                self.feeding_label(parent, offset, y, 256 - offset, color)
        elif color is not None:
            spool(parent, 0, 0, 56, color)
            text(parent, color_name(color), 72, 2, 'title', width=184)
            text(parent, 'waiting for the ACE', 72, 2 + lh('title'), 'caption', TX2, width=184)

    def print_primary(self, parent, kind, paused, lock, runout_hold):
        if kind in PENDING_LABELS:
            button(parent, 0, 0, 240, ACT_H, PENDING_LABELS[kind], 'busy')
        elif paused and runout_hold is not None:
            resume = button(parent, 0, 0, 240, ACT_H, 'Resume anyway', sub='Hold 1 s', outline=WARN,
                            hold_color=WARN, hold_tip=None,
                            on_hold=lambda: self.act('resume', what='Resume', runout_hold=runout_hold))
            resume.set_style_outline_pad(-SEL_W, 0)  # Keep the ring within the clipped tile.
        elif paused and lock:
            button(parent, 0, 0, 240, ACT_H, 'Resume', 'dim', 'play', sub=lock)
        elif paused:
            button(parent, 0, 0, 240, ACT_H, 'Resume', 'pri', 'play', cb=lambda: self.act('resume', what='Resume'))
        else:
            button(parent, 0, 0, 240, ACT_H, 'Pause', 'pri', 'pause', cb=lambda: self.act('pause', what='Pause'))

    def print_feed_button(self, parent, gate, color, runout, empty_slot, replacement, moving):
        caption = 'Slot %d' % (gate + 1) if gate is not None else 'ACE Pro'
        if runout:
            if moving:
                caption = 'Slot %d' % (empty_slot + 1) if empty_slot is not None else 'ACE Pro'
            elif empty_slot is not None:
                caption = ('Slot %d · load spool' if replacement else 'Slot %d · ran out') % (empty_slot + 1)
            else:
                caption = 'Spool ran out'
        elif color is not None:
            detail = caption + ' · ' + color_name(color)
            if measure(detail, 'caption') <= 176 - 24 - 28 - 12:
                caption = detail
        glyph = None if runout else (lambda o, x, y: spool(o, x, y, 28, color, surface=S)) if color is not None else 'spool'
        prominent = runout and not moving
        button(parent, 0, 0, 176, ACT_H, 'Filament', 'pri' if prominent else 'n', glyph, sub=caption,
               sub_color=mix(ONPRI, WARN, .43) if prominent else None,
               cb=lambda: (setattr(self, 'browse', True), self.nav('filament')))

    def print_stop(self, parent, stopping):
        if stopping:
            button(parent, 0, 0, 168, ACT_H, 'Stop', 'dim', 'stop', sub='stopping')
        else:
            button(parent, 0, 0, 168, ACT_H, 'Stop', 'dng', 'stop', sub='Hold 1 s', hold_tip=None,
                   on_hold=lambda: self.act('cancel', what='Stop'))

    def tune(self):
        pnl, close = self.open_overlay(100, 112, 600, 256, kind='sheet')
        text(pnl, 'Print speed', 24, 20, 'title')
        current = print_tune.current_speed_label(pnl)
        ring = 3  # Leave room for the outline outside the button's hit area.
        presets = [(v, Region(pnl, 24 + i * 112 - ring, 72 - ring, 104 + 2 * ring, 72 + 2 * ring))
                   for i, v in enumerate(SPEED_PRESETS)]

        def draw(parent, v, selected, waiting):
            button(parent, ring, ring, 104, 72, '%d%%' % v, 'busy' if waiting else 's2',
                   outline=TX if selected else None, size=20, cb=lambda: (
                       self.moon.send('gcode', key=('speed', v), script='M220 S%d' % v, what='Speed'), close()))

        def refresh():
            factor = (self.st().get('gcode_move') or EMPTY).get('speed_factor')
            sf = num(factor, 1.0)
            changed = print_tune.update_current_speed(current, sf)
            for v, region in presets:
                selected = sf == v / 100
                waiting = self.moon.command(('speed', v)) is not None
                changed = region.update((selected, waiting), draw, v, selected, waiting) or changed
            return changed

        self.overlay_update = refresh
        refresh()
        button(pnl, 24, 168, 552, 64, 'Close', 's2', cb=close)
        self.overlay.update_layout()

    def scr_done(self):
        self.topbar(FX, left=self.menu_pill_done, full=True)
        thumb = Region(self.scr, 528, BODY_Y, 256, 232)
        title = Region(self.scr, FX, BODY_Y, 480, 24)
        elapsed, _ = hero_readout(self.scr, TX)
        detail = text(self.scr, '', FX, 236, 'body', TX2, width=496)
        icon(self.scr, 'bed', FX, 294 - IC_S // 2, IC_S, TX3)
        bed = text(self.scr, '', FX + IC_S + 8, ty(294, 'body_s'), 'body_s', TX, width=480)
        actions = Region(self.scr, FX, ACT_Y, 572, ACT_H)
        button(self.scr, FX + 580, ACT_Y, 188, ACT_H, 'Home', 'n', 'home',
               cb=lambda: (self._dismiss_done(), self.nav('home')))
        known, present = None, False

        def missing(fn):
            nonlocal known, present
            files = self.moon.files
            if known is None or known[0] != fn or known[1] is not files:
                present = any(f['path'] == fn for f in files)
                known = fn, files
            return self.moon.files_loaded and not present

        def open_files():
            self._dismiss_done()
            self.nav('files')

        def draw_actions(parent, fn, unavailable):
            def print_again():
                if missing(fn):
                    open_files()
                else:
                    self._dismiss_done()
                    self.open_start(fn)

            if unavailable:
                button(parent, 0, 0, 376, ACT_H, 'Files', 'pri', 'folder', cb=open_files)
                text(parent, 'Original file\nunavailable', 400, ACT_H // 2 - lh('caption'), 'caption', TX2,
                     width=156, lines=2)
            else:
                button(parent, 0, 0, 376, ACT_H, 'Print again', 'pri', 'again', cb=print_again)
                button(parent, 384, 0, 188, ACT_H, 'Files', 'n', 'folder', cb=open_files)

        def draw_title(parent, fn, ok):
            heading = 'DONE' if ok else 'STOPPED'
            label = text(parent, heading, 0, 0, 'label', OK if ok else TX2, ls=1)
            label.update_layout()
            x = label.get_width() + M - 2
            name_text(parent, short_name(fn), x, 0, 'label', 480 - x, 1, TX2)

        def draw_thumb(parent, metadata):
            thumb_box(parent, 0, 0, 256, 232, metadata, r=R_CARD, outside=BG)

        def refresh():
            lp = self.last_print or {}
            fn = lp.get('file') or ''
            ok = lp.get('result') == 'complete'
            metadata = self.meta(fn)
            changed = thumb.update((metadata, thumbnail_key(metadata)), draw_thumb, metadata)
            changed = title.update((fn, ok), draw_title, fn, ok) or changed
            unavailable = missing(fn)
            changed = actions.update((fn, unavailable), draw_actions, fn, unavailable) or changed
            elapsed(dur(lp.get('duration') or 0))
            if ok:
                value = 'Finished at %s' % clock(lp.get('end'))
                if metadata and metadata.get('weight'):
                    value += ' · %d g' % round(num(metadata['weight']))
            else:
                value = 'Stopped at %d%%' % (num(lp.get('progress')) * 100)
            self.setx('done_detail', detail, value)
            return changed

        def live():
            temp = num((self.st().get('heater_bed') or {}).get('temperature'), None)
            cool = temp is not None and temp <= BED_REMOVAL_TEMP
            line = 'Bed temperature unavailable' if temp is None else (
                'Bed %d° · Ready to remove' % round(temp) if cool else
                'Bed %d° · Cooling to %d° for removal' % (round(temp), BED_REMOVAL_TEMP))
            self.setx('bed', bed, line)
            if self.cache.get('bed_cool') != cool:
                self.cache['bed_cool'] = cool
                bed.set_style_text_color(lv.color_hex(OK if cool else TX), 0)

        self.current.parts.append(refresh)
        self.upd.append(live)

    def menu_pill_done(self, x, y):
        pill(self.scr, x, y, 120, 'Menu', IC['menu'], cb=lambda: (self._dismiss_done(), self.nav('home')))

    def _dismiss_done(self):
        self.done_seen = self.print_seq

    # ---------------------------------------------------------------- system screens
    def scr_offline(self):
        chrome = box(self.scr, 0, 0, W, TOP_Y + TOP_H)
        self.topbar(FX, offline=True, parent=chrome, overline='OFFLINE')
        view = self.current
        body = Region(self.scr, STATUS_X, 124, STATUS_W, 156)
        ip = text(self.scr, '', STATUS_X + 16, 284, 'caption', TX3, width=STATUS_W - 32)
        actions = Region(self.scr, STATUS_X, 312, STATUS_W, 152)

        view.wake_deadline = self.moon.retry_deadline

        def retry():
            self.moon.retry_connection()
            refresh()

        def draw_body(parent, phase, was, retry_failed):
            view.waiting_status = wait_status(os.path.join(HERE, 'boot-assets'), phase)
            headline = {'printer_offline': 'Printer offline', 'starting': 'Almost ready…',
                        'loading': 'Reconnecting…' if self.moon.last_online else 'Waiting for printer…'}[phase]
            icon(parent, 'offline' if phase == 'printer_offline' else 'restart', 16, 8, IC_S, TX3)
            text(parent, headline, 48, 4, 'title', width=STATUS_W - 64)
            explanation = ('The printer firmware is starting.' if phase == 'starting' else
                           'Retry couldn’t connect.\nWait a minute or check Wi-Fi.' if retry_failed else
                           'Can’t reach the printer service.\nIt usually recovers by itself.\nWait a minute or check Wi-Fi.')
            width = STATUS_W - 32
            text(parent, explanation, 16, 40, 'caption', TX2, width=width, lines=3)
            if was:
                text(parent, 'A print was running.\nIt may still be running.', 16, 108, 'caption', WARN,
                     width=width, lines=2)
            if self.boot_reveal is not None and self.view == VIEWS['offline']:
                self.boot_reveal.use_wait_status(view.waiting_status)

        def refresh():
            long = self.offline_long()
            phase = 'printer_offline' if long else 'starting' if self.booting() else 'loading'
            was = (self.moon.last_online.get('print_stats') or {}).get('state') in ACTIVE
            (chrome.remove_flag if long else chrome.add_flag)(lv.OBJ_FLAG.HIDDEN)
            status = self.moon.retry_status if long else None
            args = phase, was, status == 'failed'
            changed = body.update(args, draw_body, *args)
            net = self.moon.net
            wifi = ' · '.join(value for value in (net.get('ip'), net.get('ssid')) if value) or 'Not connected'
            self.setx('offline_wifi', ip, 'Wi-Fi · ' + wifi if long else '')
            pending = status == 'pending'
            return actions.update((long, pending), self.offline_actions, long, pending, retry) or changed

        self.current.parts.append(refresh)

    def mount_waiting_hero(self, screen, reveal):
        frame = reveal.frame if reveal is not None and reveal.buffer is not None else None
        previous = self.screens.get(self.view)
        hero = getattr(previous, 'hero3d', None)
        index = frame.index if frame is not None else (hero.frame if hero is not None else 0)
        assets = os.path.join(HERE, 'boot-assets')
        pixels = wait_hero(assets, lv, index, frame.digest if frame is not None else None)
        if pixels is not None:
            native_image(lv, screen.root, pixels, *HOME_HERO_RECT).move_background()
        else:
            self.mount_static_hero(screen)

    def offline_actions(self, parent, show, pending, retry):
        if show:
            control = button(parent, 0, 0, STATUS_W, ACT_H, 'Connecting…' if pending else 'Retry connection',
                             'dim' if pending else 'pri', cb=None if pending else retry)
            if pending:
                control.title.set_style_text_color(lv_color(TX3), 0)
            button(parent, 0, ACT_H + G, STATUS_W, ACT_H, 'Stock screen at next power-on',
                   sub='Hold to schedule', on_hold=self.schedule_stock_screen)

    def schedule_stock_screen(self):
        from reboot_guard import schedule_stock_boot, stock_boot_marker

        try:
            schedule_stock_boot(stock_boot_marker())
            notice = 'When safe, turn the printer off and on to use the stock screen.'
            failed = False
        except (OSError, ValueError):
            log.exception('Could not schedule the stock screen')
            notice = 'Could not schedule the stock screen'
            failed = True
        self.moon.notice = (notice, failed, time.monotonic())
        self.ui_wake.notify()

    def scr_error(self):
        self.topbar(FX)
        overline = text(self.scr, '', FX, baseline(40, 'label'), 'label', BAD, ls=1)
        body = Region(self.scr, FX, BODY_Y, FW, ACT_Y - BODY_Y - M)
        actions = Region(self.scr, FX, ACT_Y, FW, ACT_H)

        def refresh():
            wh = self.st().get('webhooks') or {}
            firmware = wh.get('state') not in (None, 'ready')
            self.setx('error_overline', overline, 'PRINTER STOPPED' if firmware else 'PRINT FAILED')
            msg, ip = self.err_msg(), self.moon.net.get('ip')
            changed = body.update((firmware, msg, ip), self.error_body, firmware, msg, ip)
            restarting = self.moon.command('firmware_restart') is not None
            return actions.update((firmware, restarting), self.error_actions, firmware, restarting) or changed

        self.current.parts.append(refresh)

    def error_body(self, parent, firmware, msg, ip):
        log.warning('%s: %s', 'Firmware stopped' if firmware else 'Print failed', msg)
        title, body = error_copy(msg, 'The printer needs attention' if firmware else 'The print stopped with an error',
                                 'Check the printer before restarting the firmware.' if firmware
                                 else 'Check the printer before starting a new print.')
        heading = wrap(parent, title, 0, 0, 'headline', TX, FW, 2)
        y = heading.get_height() + M
        card = box(parent, 0, y, FW, ACT_Y - BODY_Y - y - M, r=R_CARD, border=S2, bw=HAIR)
        diagnostics = firmware or ip
        width = 576 if diagnostics else FW - 2 * PAD
        inset = PAD - HAIR
        plain = wrap(card, body, inset, inset, 'body', TX2, width, 2)
        diagnostics_height = 96 + G + 2 * lh('caption') if diagnostics else 0
        card.set_height(inset + max(plain.get_height(), diagnostics_height) + PAD + HAIR)
        label_width = 128
        label_x = FW - PAD - HAIR - label_width
        if ip:
            white = box(card, label_x + (label_width - 96) // 2, inset, 96, 96, bg=QR_LIGHT)
            qr = lv.qrcode(white)
            qr.set_size(80)
            qr.set_light_color(lv_color(QR_LIGHT))
            qr.set_pos(8, 8)
            qr.remove_flag(lv.OBJ_FLAG.CLICKABLE)
            qr.update('http://%s:7125/server/files/klippy.log' % ip)
            text(card, 'Scan for the\ntechnical log', label_x, inset + 96 + G, 'caption', TX2,
                 width=label_width, align='center', lines=2)
        elif firmware:
            icon(card, 'log', label_x + (label_width - IC_S) // 2, inset + 34, IC_S, TX2)
            text(card, 'Log unavailable', label_x, inset + 34 + IC_S + G, 'caption', TX2,
                 width=label_width, align='center', lines=2)

    def error_actions(self, parent, firmware, restarting):
        if firmware:
            button(parent, 0, 0, 376, ACT_H, 'Restarting…' if restarting else 'Restart firmware',
                   'busy' if restarting else 'pri', 'restart',
                   cb=lambda: self.moon.send('firmware_restart', what='Restart firmware', done='Firmware restarting…'))
            button(parent, 376 + G, 0, FW - 376 - G, ACT_H, 'Stock screen at next power-on',
                   sub='Hold to schedule', on_hold=self.schedule_stock_screen)
        else:
            button(parent, 0, 0, 376, ACT_H, 'OK', 'pri', 'check',
                   cb=lambda: (setattr(self, 'err_seen', self.print_seq), self.go('home')))
            button(parent, 376 + G, 0, FW - 376 - G, ACT_H, 'Files', 'n', 'folder',
                   cb=lambda: (setattr(self, 'err_seen', self.print_seq), self.nav('files')))

    def rail_slide_active(self):
        return (self.snapshots is not None and getattr(self.snapshots, 'pipelined_active', False)
                and self.snapshots.effect == 'slide')

    def rail_transition_active(self):
        return self.rail_slide_active() or getattr(self.display_pipeline, 'native_transition', False)

    def run(self):
        display = self.display_pipeline
        handle_wake = safe(self.handle_wake)
        deferred_wakes = set()
        was_transitioning = False
        recovery = os.environ.get('KOBRA_UI_RECOVERY_NOTICE')
        if recovery:
            try:
                with open(recovery) as record:
                    self.moon.notice = (record.read().strip(), False, time.monotonic())
            except OSError:
                pass
        previous_fd = signal.set_wakeup_fd(self.ui_wake.write_fd, warn_on_full_buffer=False)
        self.kms_loop_running = True
        try:
            self.keep_stock_paused()
            if PROFILE_STARTUP:
                startup_event('input dispatch ready')
            # The Rinkhals fbdev driver installs LVGL's monotonic clock.
            while not _stop_requested:
                wake_was_pending = self._wake_pending
                if wake_was_pending and time.monotonic() >= self.wake_deadline:
                    self.service_display_wake()
                self.ui_priority.service()
                if display is not None:
                    if self.rail_transition_active():
                        was_transitioning = True
                        if not self.pointer.reports.queue:
                            display.service_rail_transition(self.pointer.fd, self.ui_wake.fd)
                    display.service()
                if (snapshots := self.snapshots) is not None:
                    snapshots.advance()
                    if snapshots.waiting and not self.touching() and (
                            snapshots.backend is None or not snapshots.backend.busy):
                        try:
                            self.render()
                        except BootOwnershipError:
                            raise
                        except Exception:
                            log.exception('Deferred render failed')
                            snapshots.waiting = False
                            self.cancel_rail_nav('deferred-error')
                            display.resume_flushes()
                            self.request_update()
                if self._wake_pending:
                    self.service_display_wake()
                transitioning = self.rail_transition_active()
                if not transitioning and self.rail_target is None:
                    if (release_work := getattr(self, 'rail_release_work', None)) is not None and not self.touching():
                        self.finish_release_work(*release_work)
                    if (moon_view := getattr(self, 'rail_moon_view', None)) is not None:
                        self.rail_moon_view = None
                        self.moon.set_view(moon_view)
                    if deferred_wakes:
                        handle_wake(bytes(deferred_wakes))
                        deferred_wakes.clear()
                    if getattr(self, 'rail_files_pending', False):
                        self.rail_files_pending = False
                        self.request_files_window(shown=self.view == BROWSE_VIEWS['files'])
                    if was_transitioning:
                        self.request_update()
                was_transitioning = transitioning
                delay_ms = FRAME_MS if transitioning else lv.timer_handler()
                if _stop_requested:
                    break
                if not transitioning and self.rail_transition_active():
                    continue  # The release callback handed presentation back from native code.
                if self.pointer.error is not None:
                    raise self.pointer.error
                if self.supervisor_ready is not None and self.home_scanned_out:
                    if display is not None and display.drm_fd is not None:
                        try:
                            mark_home_ready(self.supervisor_ready)
                        except OSError:
                            log.exception('Cannot publish the supervisor Home marker')
                        self.supervisor_ready = None
                        self.disp.remove_event_cb_with_user_data(self.startup_frame, None)
                    else:
                        self.home_scanned_out = False
                if self.idle_input_ready:
                    self.idle_input_ready = False
                    if not self.press_frame_pending():
                        self.read_touch()
                        continue
                if (self._wake_pending and not wake_was_pending
                        or (display is not None and display.service())):
                    continue
                input_deferred = self.press_frame_pending()
                if not input_deferred and self.pointer.reports.queue:
                    self.read_touch()
                    continue
                drm_fd = display.drm_fd if display is not None else None
                flip_deadline = display.flip_deadline if display is not None else None
                if flip_deadline is not None:
                    delay_ms = min(delay_ms, max(0, 1000 * (flip_deadline - time.monotonic())))
                if self._wake_pending:
                    wake_at = self.wake_deadline
                    if self.wake_paint is not None and self.wake_paint[1]:
                        wake_at = min(wake_at, self.wake_paint[1])
                    delay_ms = min(delay_ms, max(0, 1000 * (wake_at - time.monotonic())))
                if input_deferred and self.press_fbdev_until:
                    delay_ms = min(delay_ms, max(0, 1000 * (self.press_fbdev_until - time.monotonic())))
                ready = self.ui_wake.wait(None if input_deferred else self.pointer.fd, drm_fd, delay_ms)
                if _stop_requested:
                    break
                if drm_fd in ready and drm_fd == display.drm_fd:
                    if display.present(ready=True):
                        self.ui_priority.extend()
                        if self.rail_transition_active():
                            display.service()
                if self.pointer.fd in ready:
                    self.read_touch()
                if self.ui_wake.fd in ready:
                    if self.rail_transition_active():
                        events = self.ui_wake.drain()
                        deferred_wakes.update(events)
                        if (MEMORY_CHANGED in events or STOCK_PAUSED in events or not self.moon.state.get('online')
                                or self.pstate() not in ('standby', 'complete')):
                            self.snapshots.cancel()
                    elif self.rail_target is not None:
                        events = self.ui_wake.drain()
                        if MEMORY_CHANGED in events or STOCK_PAUSED in events or not self.moon.state.get('online'):
                            handle_wake(events)
                        else:
                            deferred_wakes.update(events)
                    else:
                        handle_wake()
                self.service_rail_press()
        finally:
            self.kms_loop_running = False
            if self.stock_watch is not None:
                self.stock_watch.stopped.set()
            if self.memory_budget is not None:
                self.memory_budget.stopped.set()
            self.ui_priority.close()
            signal.set_wakeup_fd(previous_fd)
            try:
                if display is not None:
                    display.close()
            finally:
                self.pointer.close()
                self.backlight(255)


def stop_requested(*_):
    global _stop_requested
    _stop_requested = True


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, stop_requested)
    try:
        if PROFILE_STARTUP:
            try:
                with open('/proc/self/stat') as stat:
                    ticks = int(stat.read().rsplit(') ', 1)[1].split()[19])
                startup_event('process started', ticks / os.sysconf('SC_CLK_TCK'))
            except (IndexError, OSError, ValueError):
                log.warning('Process start time unavailable')
            for event, uptime in _startup_profile:
                startup_event(event, uptime)
        try:
            with open('/proc/self/oom_score_adj', 'w') as f:
                f.write('250')
        except OSError as error:
            log.warning('Cannot set UI oom_score_adj: %s', error)
        if os.environ.get('KOBRA_PERF') == '1':
            try:
                from perfmon import install
                install(lv, App, widget_event)
            except Exception:
                log.exception('perf hook disabled')
        with open('/tmp/kobra-ui-app.pid', 'w') as f:
            f.write(str(os.getpid()))
        App().run()
    except Exception:
        set_backlight(255)
        log.error(traceback.format_exc())
        raise
