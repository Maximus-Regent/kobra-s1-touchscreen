"""Shared timing, dirty-frame scheduling, and linear fill geometry."""
import logging
import time


def ease_out(t):
    return 1 - (1 - t) ** 3


def spring_out(t):
    u = t - 1
    return 1 + 1.65 * u ** 3 + .65 * u ** 2


# Motion tokens. Durations are seconds unless marked MS.
FRAME_MS = 13  # Panel period at 76.22 Hz is 13.12 ms.
PANEL_PERIOD_S = 1 / 76.22
TOUCH_MS = 8
PRESS_OUT = .13, spring_out
TAB_IN = 0.0
DIALOG_IN = 0.0
DIALOG_OUT = 0.0
BANNER_IN = 0.0
BANNER_OUT = 0.0
BANNER_SECONDS = 6.0
WAKE_SWALLOW_S = .4
HOLD_SECONDS = 1.0
HOLD_INSET_PX = 16
HOLD_BOTTOM_PX = 10
HOLD_HEIGHT_PX = 4
PROGRESS_STEP_PX = 3
SETTLE = .22, spring_out
FLICK = .28, ease_out
FLICK_SAMPLE_MS = 80
FLICK_SAMPLES = 8
FLICK_STALE_MS = 45
FLICK_MIN_PX_S = 450
TAP_SLOP = 12               # Euclidean displacement also arms dragging.
PAGE_SWIPE = 52
PAGE_DOMINANCE = 1.6
DRAG_FILTER_HZ = 8
DRAG_FILTER_BETA = .035     # Hz per px/s.
PAGE_TRAVEL_PX = 80
EDGE_TRAVEL_PX = 32


log = logging.getLogger(__name__)


class LinearFill:
    """Retain two fixed-radius caps and resize only the square strip."""

    def __init__(self, lv, box, parent, x, y, height, color):
        self.x = x
        self.height = height
        self.hidden = lv.OBJ_FLAG.HIDDEN
        self.width = 0
        self.strip = box(parent, x + height // 2, y, 0, height, bg=color)
        self.start = box(parent, x, y, height, height, bg=color, r=height // 2)
        self.end = box(parent, x, y, height, height, bg=color, r=height // 2)
        self.parts = (self.strip, self.start, self.end)
        for part in self.parts:
            part.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT)
            part.add_flag(self.hidden)

    def set_width(self, width):
        if width == self.width:
            return False
        if width:
            span = max(0, width - self.height)
            self.strip.set_width(span)
            self.end.set_x(self.x + span)
        if bool(width) != bool(self.width):
            for part in self.parts:
                if width:
                    part.remove_flag(self.hidden)
                else:
                    part.add_flag(self.hidden)
        self.width = width
        return True


class Motion:
    """One timer for dirty surfaces, with tracks removed when their LVGL object dies."""

    def __init__(self, lv, display, widget_event):
        self.lv = lv
        self.widget_event = widget_event
        self.refresh = display.get_refr_timer()
        self.tracks = {}
        self.bound = set()
        self.waiting_for_paint = False
        self.press_pending = False
        self.timer = lv.timer_create(self.step, FRAME_MS, None)
        self.timer.pause()
        widget_event(display, self.painted, lv.EVENT_CODE.REFR_READY)

    def request_frame(self):
        self.refresh.ready()

    def request_press_frame(self):
        self.press_pending = True
        self.request_frame()

    def start(self, owner, update, spec, done=None, after_paint=False):
        key = owner._pointer
        if key not in self.bound:
            self.widget_event(owner, self.forget, self.lv.EVENT_CODE.DELETE)
            self.bound.add(key)
        if not self.tracks:
            self.timer.reset()
            self.timer.resume()
        duration, ease = spec
        start = None if after_paint else time.monotonic()
        self.tracks[key] = [start, duration, ease, update, done]
        self.waiting_for_paint |= after_paint
        if update(0.0) or after_paint:
            self.request_frame()

    def painted(self, _):
        self.press_pending = False
        if self.waiting_for_paint:
            now = time.monotonic()
            for track in self.tracks.values():
                if track[0] is None:
                    track[0] = now
            self.waiting_for_paint = False

    def stop(self, owner):
        self.tracks.pop(owner._pointer, None)
        if not self.tracks:
            self.timer.pause()

    def forget(self, e):
        owner = e.get_current_target_obj()
        self.bound.discard(owner._pointer)
        self.stop(owner)

    def step(self, _):
        now = time.monotonic()
        dirty = False
        for key, track in tuple(self.tracks.items()):
            if self.tracks.get(key) is not track:
                continue  # A completion can delete another object's track.
            start, duration, ease, update, done = track
            if start is None:
                continue
            t = min(1.0, (now - start) / duration)
            if t == 1.0:
                del self.tracks[key]
            try:
                dirty |= bool(update(ease(t) if ease is not None else t))
                if t == 1.0 and done is not None:
                    done()
                    dirty = True
            except Exception:
                self.tracks.pop(key, None)
                log.exception('motion update failed')
        if dirty:
            self.request_frame()
        if not self.tracks:
            self.timer.pause()

    def translate(self, obj, axis, start, end, spec, done=None, after_paint=False):
        """Apply hero or paging physics in whole pixels."""
        set_position = obj.set_style_translate_x if axis == 'x' else obj.set_style_translate_y
        last = None

        def draw(t):
            nonlocal last
            pos = round(start + (end - start) * t)
            if pos == last:
                return False
            last = pos
            set_position(pos, 0)
            return True

        self.start(obj, draw, spec, done=done, after_paint=after_paint)

