"""Shared timing, dirty-frame scheduling, and linear fill geometry."""
import logging
import os
import time


RAIL_MAX_SLOTS = 17  # Matches the native transition state.


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    return 4 * t ** 3 if t < .5 else 1 - 4 * (1 - t) ** 3


def spring_out(t):
    u = t - 1
    return 1 + 1.65 * u ** 3 + .65 * u ** 2


def progress_ease(t):
    # Progress moves only a few pixels at a time. Four paints keep its easing
    # visible without drawing the same long strip at every panel refresh.
    return ease_out(round(t * 4) / 4)


# Motion tokens. Durations are seconds unless marked MS.
FRAME_MS = 13  # Panel period at 76.22 Hz is 13.12 ms.
PANEL_PERIOD_S = 1 / 76.22
TOUCH_MS = 8
PRESS_OUT = .13, spring_out
TAB_IN = 0.0
MODAL_IN = .075, ease_out
MODAL_STEPS = 3  # At most three panel-only redraws after the initial scrim paint.
DIALOG_TRAVEL_PX = 10
DIALOG_START_OPA = 176
SHEET_TRAVEL_PX = 24
BANNER_IN = .18, ease_out
BANNER_OUT = .10, ease_out
SWAP = .18, ease_out
SWAP_OPA = 112  # The incoming controls are legible on the first frame.
MAX_REGION_PIXELS = 40_000
TRANSIENT_PIXELS = 96_000
MAX_SURFACE_GAP = .020
MAX_SLOW_STEPS = 2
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
LIVE_PROGRESS = .13, progress_ease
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

    def fade_to(self, target, duration, *, immediate=False):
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
        if immediate:
            self.step(self.timer, immediate=True)

    def set_level(self, level):
        if self.write(level) is False:
            return False
        self.level = level
        return True

    def step(self, timer, *, immediate=False):
        elapsed = BACKLIGHT_STEP_MS / 1000 if immediate else time.monotonic() - self.started
        progress = min(1., elapsed / self.duration)
        eased = progress * progress * (3 - 2 * progress)
        level = round(self.origin + (self.target - self.origin) * eased)
        if immediate and level == self.origin:
            level += 1 if self.target > self.origin else -1
        # A timer tick can round below the first step that was written ahead of the curve.
        if (level - self.level) * (self.target - self.origin) > 0 and not self.set_level(level):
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


class EasedValue:
    """Retarget a visible integer from its last painted value."""

    def __init__(self, motion, owner, draw, visible):
        self.motion, self.owner = motion, owner
        self.draw, self.visible = draw, visible
        self.value = self.target = None

    def paint(self, value):
        if value == self.value:
            return False
        self.draw(value)
        self.value = value
        return True

    def set(self, target, *, snap=False):
        if snap or self.value is None or not self.visible():
            self.motion.stop(self.owner)
            self.target = target
            return self.paint(target)
        if target == self.target:
            return False
        self.target = target
        start = self.value
        if abs(target - start) <= 1:
            self.motion.stop(self.owner)
            return self.paint(target)

        def update(t):
            if not self.visible():
                self.motion.stop(self.owner)
                self.target = self.value
                return False
            return self.paint(round(start + (target - start) * t))

        self.motion.start(self.owner, update, LIVE_PROGRESS)
        return False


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

    def start(self, owner, update, spec, done=None, after_paint=False, paused=None, budgeted=False):
        key = owner._pointer
        if key not in self.bound:
            self.widget_event(owner, self.forget, self.lv.EVENT_CODE.DELETE)
            self.bound.add(key)
        if not self.tracks:
            self.timer.reset()
            self.timer.resume()
        duration, ease = spec
        start = None if after_paint else time.monotonic()
        self.tracks[key] = [start, duration, ease, update, done, paused, [None, 0] if budgeted else None]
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
            start, duration, ease, update, done, paused, cadence = track
            if start is None:
                continue
            if paused is not None and paused():
                if cadence is not None:
                    cadence[:] = None, 0
                continue
            t = min(1.0, (now - start) / duration)
            if cadence is not None:
                last, missed = cadence
                missed = missed + 1 if last is not None and now - last > MAX_SURFACE_GAP else 0
                cadence[:] = now, missed
                # Two slow refresh intervals in a row. Let input and live drawing win.
                if missed >= MAX_SLOW_STEPS:
                    t = 1.0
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


class SurfaceMotion:
    """Animate live surfaces and short-lived, noninteractive copies of replaced content."""

    def __init__(self, motion, directory, delete, available, touching):
        self.motion, self.lv = motion, motion.lv
        self.directory, self.delete = directory, delete
        self.available, self.touching = available, touching
        config = os.environ.get('KOBRA_SURFACE_MOTION', 'sheet,dialog,banner,swap')
        self.enabled = {kind.strip().lower() for kind in config.split(',')}
        self.exiting = None
        self.copies = {}
        self.take = None
        self.inputs = set()

    @property
    def unpainted(self):
        return self.motion.waiting_for_paint and any(
            (track := self.motion.tracks.get(key)) is not None and track[0] is None
            for key in self.inputs)

    def allowed(self, kind):
        return kind in self.enabled and self.available()

    def enter(self, panel, kind):
        """Animate a visual holder that does not own press feedback."""
        if not self.allowed(kind):
            return
        if kind == 'banner':
            panel.update_layout()
            panel.banner_edge = -(panel.get_height() + panel.get_y())
            self.animate(panel, panel.banner_edge, 0, BANNER_IN)
        else:
            travel = SHEET_TRAVEL_PX if kind == 'sheet' else DIALOG_TRAVEL_PX
            self.animate(panel, travel, 0, MODAL_IN, dialog=kind == 'dialog')

    def exit(self, owner):
        if owner is None:
            return
        edge = getattr(owner, 'banner_edge', None)
        if edge is None or not self.allowed('banner'):
            self.delete(owner)
            return
        self.clear_exit()
        self.disable_input(owner)
        self.exiting = owner
        self.animate(owner, owner.banner_offset, edge, BANNER_OUT, closing=True)

    def clear_exit(self):
        if self.exiting is not None:
            self.delete(self.exiting)
            self.exiting = None

    def wait_for_frame(self, obj):
        if obj._pointer not in self.inputs:
            self.inputs.add(obj._pointer)
            self.motion.widget_event(obj, lambda _: self.inputs.discard(obj._pointer),
                                     self.lv.EVENT_CODE.DELETE)

    def disable_input(self, obj):
        obj.remove_flag(self.lv.OBJ_FLAG.CLICKABLE)
        for i in range(obj.get_child_count()):
            self.disable_input(obj.get_child(i))

    def animate(self, panel, start, end, spec, *, dialog=False, closing=False):
        modal = spec is MODAL_IN
        steps = MODAL_STEPS
        if modal and not dialog:
            # Large sheets need at most one intermediate position before settling.
            spec = .040, ease_out
            steps = 2
        elif spec is BANNER_IN:
            start = max(start, -8)  # Keep the label on screen during the entrance.
        last = None

        def draw(t):
            nonlocal last
            if modal:
                t = round(t * steps) / steps
            y = round(start + (end - start) * t)
            state = t if dialog else y
            if state == last:
                return False
            last = state
            panel.set_style_translate_y(y, 0)
            if dialog:
                panel.set_style_opa(round(DIALOG_START_OPA + (255 - DIALOG_START_OPA) * t), 0)
            if not modal:
                panel.banner_offset = y
            return True

        self.motion.start(panel, draw, spec, done=self.clear_exit if closing else None,
                          after_paint=not closing, paused=None if closing else self.touching,
                          budgeted=modal)
        if not closing:
            self.wait_for_frame(panel)

    def capture(self, obj):
        """Take a bounded copy of a visible object's pixels before its content changes."""
        lv = self.lv
        if not self.allowed('swap') or not lv._lvgl.lv_obj_is_visible(obj._pointer):
            return None
        obj.update_layout()
        area = lv.ffi.new('lv_area_t *')
        lv._lvgl.lv_obj_get_coords(obj._pointer, area)
        width, height = area.x2 - area.x1 + 1, area.y2 - area.y1 + 1
        if width <= 0 or height <= 0 or width * height > MAX_REGION_PIXELS:
            return None
        if self.take is None:
            self.take = self.snapshot_function()
        if not self.take:
            return None
        used = sum(self.copies.values())
        limit = min(MAX_REGION_PIXELS, TRANSIENT_PIXELS - used)
        if width * height > limit:
            return None
        ptr = self.take(int(lv.ffi.cast('uintptr_t', obj._pointer)), lv.COLOR_FORMAT.ARGB8888.value)
        if ptr:
            buffer = lv.ffi.gc(lv.ffi.cast('lv_draw_buf_t *', ptr), lv._lvgl.lv_draw_buf_destroy)
            w, h = buffer.header.w, buffer.header.h
            if w * h <= limit:
                return buffer, area.x1 - (w - width) // 2, area.y1 - (h - height) // 2, w * h
            lv.ffi.release(buffer)
        return None

    def snapshot_function(self):
        import ctypes
        from pathlib import Path

        lv = self.lv
        library = ctypes.CDLL(str(Path(lv.__file__).with_name(lv._target_library)),
                              mode=ctypes.RTLD_GLOBAL)
        try:
            take = library.lv_snapshot_take
        except AttributeError:
            try:
                take = ctypes.CDLL(str(Path(self.directory) / 'fx_snapshot.so')).lv_snapshot_take
            except (OSError, AttributeError):
                log.info('Surface snapshots unavailable')
                return False
        take.argtypes = ctypes.c_void_p, ctypes.c_int
        take.restype = ctypes.c_void_p
        return take

    def crossfade(self, snapshot, parent):
        if snapshot is None:
            return
        lv = self.lv
        buffer, x, y, pixels = snapshot
        parent.update_layout()
        area = lv.ffi.new('lv_area_t *')
        lv._lvgl.lv_obj_get_coords(parent._pointer, area)
        image = lv.image(parent)
        image.add_flag(lv.OBJ_FLAG.IGNORE_LAYOUT)
        image.remove_flag(lv.OBJ_FLAG.CLICKABLE | lv.OBJ_FLAG.SCROLLABLE)
        image.set_pos(x - area.x1, y - area.y1)
        lv._lvgl.lv_image_set_src(image._pointer, buffer)
        self.copies[image] = pixels

        def release(_):
            self.copies.pop(image, None)
            self.inputs.discard(image._pointer)
            lv._lvgl.lv_image_cache_drop(buffer)
            lv.ffi.release(buffer)

        self.motion.widget_event(image, release, lv.EVENT_CODE.DELETE)
        last = -1

        def draw(t):
            nonlocal last
            opacity = round(SWAP_OPA * (1 - t))
            if opacity == last:
                return False
            image.set_style_image_opa(opacity, 0)
            last = opacity
            return True

        self.motion.start(image, draw, SWAP, done=lambda: self.delete(image),
                          after_paint=True, budgeted=True)
        self.inputs.add(image._pointer)

    def clear_copies(self):
        for image in tuple(self.copies):
            self.delete(image)

    def reveal(self, obj):
        """A new, already-legible region can finish fading in while it accepts taps."""
        if not self.allowed('swap') or not self.lv._lvgl.lv_obj_is_visible(obj._pointer):
            return
        last = -1

        def draw(t):
            nonlocal last
            opacity = round(255 - SWAP_OPA * (1 - t))
            if opacity == last:
                return False
            obj.set_style_opa(opacity, 0)
            last = opacity
            return True

        self.motion.start(obj, draw, SWAP, after_paint=True)
        self.wait_for_frame(obj)

