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
BACKLIGHT_STEP_MS = 20
BACKLIGHT_DIM_S = .28
BACKLIGHT_WAKE_S = .18
WAKE_FRAME_TIMEOUT_S = 1.
HOLD_SECONDS = 1.0
HOLD_INSET_PX = 16
HOLD_BOTTOM_PX = 10
HOLD_HEIGHT_PX = 4
PROGRESS_STEP_PX = 3
SETTLE = .22, spring_out
FLICK = .28, ease_out
FLICK_SAMPLE_MS = 80
FLICK_SAMPLES = 24
FLICK_STALE_MS = 45
FLICK_MIN_PX_S = 450
TAP_SLOP = 12               # Euclidean displacement also arms dragging.
PAGE_SWIPE = 52
PAGE_DOMINANCE = 1.6
PAGE_JITTER_PX = 4
EDGE_TRAVEL_PX = 32
EDGE_GAIN = .55


log = logging.getLogger(__name__)


def flick_travel(speed):
    # A cubic ease-out starts at 3 * distance / duration.
    return speed * FLICK[0] / 3


def rubber_band(distance):
    stretch = EDGE_GAIN * distance
    return EDGE_TRAVEL_PX * stretch / (EDGE_TRAVEL_PX + abs(stretch))


class ScrollSurface:
    """Translate one content holder inside a fixed LVGL viewport."""

    def __init__(self, viewport, content, axis, span):
        self.viewport = viewport
        self.content = content
        self.axis = axis
        self.span = span
        self.minimum = self.position = 0
        self.translate = content.set_style_translate_x if axis == 'x' else content.set_style_translate_y

    def contains(self, area, x, y):
        self.viewport.get_coords(area)
        rect = area._pointer[0]
        return rect.x1 <= x <= rect.x2 and rect.y1 <= y <= rect.y2

    def clamp(self, position):
        return max(self.minimum, min(0, position))

    def resize(self, motion, extent):
        minimum = min(0, self.span - extent)
        if minimum != self.minimum:
            motion.stop(self.content)
            self.minimum = minimum
            self.shift(self.clamp(self.position))
        if self.axis == 'x':
            self.content.set_width(max(extent, self.span))
        else:
            self.content.set_height(max(extent, self.span))

    def drag_origin(self):
        # Invert the edge curve when catching a moving surface under a finger.
        edge = self.clamp(self.position)
        pull = self.position - edge
        return edge + pull * EDGE_TRAVEL_PX / (EDGE_GAIN * max(1, EDGE_TRAVEL_PX - abs(pull)))

    def shift(self, position):
        position = round(position)
        if position == self.position:
            return False
        self.position = position
        self.translate(position, 0)
        return True

    def pull(self, position):
        edge = self.clamp(position)
        return self.shift(edge + rubber_band(position - edge))

    def release(self, motion, speed, animate):
        start = self.position
        edge = self.clamp(start)
        end = start + flick_travel(speed)
        if not animate:
            target = self.clamp(end) if start == edge and abs(speed) >= FLICK_MIN_PX_S else edge
            if self.shift(target):
                motion.request_frame()
        elif start != edge:
            motion.start(self.content, lambda t: self.shift(start + (edge - start) * t), SETTLE)
        elif self.minimum < 0 and abs(speed) >= FLICK_MIN_PX_S:
            rebound = None if end == self.clamp(end) else lambda: self.release(motion, 0, True)
            motion.start(self.content, lambda t: self.pull(start + (end - start) * t), FLICK, done=rebound)


class BrightnessRamp:
    """Write at most one PWM level per tick, with no timer running at rest."""

    def __init__(self, lv, write, can_ramp):
        self.write = write
        self.can_ramp = can_ramp
        self.supported = None
        self.level = self.target = 255
        self.timer = lv.timer_create(self.step, BACKLIGHT_STEP_MS, None)
        self.timer.pause()

    def fade_to(self, target, duration):
        if self.supported is None:
            self.supported = self.can_ramp()
        self.target = target
        if not self.supported or self.level == target:
            self.timer.pause()
            self.set_level(target)
            return
        self.origin = self.level
        self.started = time.monotonic()
        self.duration = duration
        self.timer.reset()
        self.timer.resume()

    def set_level(self, level):
        if self.write(level) is False:
            return False
        self.level = level
        return True

    def step(self, timer):
        progress = min(1., (time.monotonic() - self.started) / self.duration)
        eased = progress * progress * (3 - 2 * progress)
        level = round(self.origin + (self.target - self.origin) * eased)
        if level != self.level and not self.set_level(level):
            self.supported = False
            self.set_level(self.target)
            timer.pause()
        elif progress == 1.:
            timer.pause()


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
        stopped = self.tracks.pop(owner._pointer, None) is not None
        if not self.tracks:
            self.timer.pause()
        return stopped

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

