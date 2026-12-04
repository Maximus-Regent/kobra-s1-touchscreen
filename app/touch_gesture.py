"""Classify raw contacts and project release momentum from report timestamps."""
from collections import deque

from ui_motion import (FLICK_MIN_PX_S, FLICK_SAMPLE_MS, FLICK_SAMPLES, FLICK_STALE_MS,
                       PAGE_DOMINANCE, PAGE_JITTER_PX, PAGE_SWIPE, TAP_SLOP, flick_travel, rubber_band)


class Contact:
    def __init__(self, x, y, us, files_view=None, scroll=None):
        self.x0, self.y0 = x, y
        self.x, self.y = x, y
        self.us = us
        self.files_view = files_view
        self.page_x = x
        self.caught = False
        self.scroll = scroll
        self.scroll_origin = scroll.drag_origin() if scroll is not None else 0
        self.dragged = False
        self.axis = None
        self.samples = (deque([(us, x, y)], maxlen=FLICK_SAMPLES)
                        if files_view is not None or (scroll is not None and scroll.minimum < 0) else None)

    def drag_target(self, pressed):
        """Identify a pressed tile or a control inside the captured scroll content."""
        if pressed is None or self.samples is None:
            return False
        if self.files_view is not None:
            return getattr(pressed, 'file_path', None) is not None
        content = self.scroll.content._pointer
        while pressed is not None:
            if pressed._pointer == content:
                return True
            pressed = pressed.get_parent()
        return False

    def move(self, x, y, us):
        if (x, y) == (self.x, self.y):
            return
        if self.axis is None:
            dx, dy = abs(x - self.x0), abs(y - self.y0)
            if dx * dx + dy * dy >= TAP_SLOP * TAP_SLOP:
                self.dragged = True
                if dx >= PAGE_DOMINANCE * dy:
                    self.axis = 'x'
                elif dy >= PAGE_DOMINANCE * dx:
                    self.axis = 'y'
        if self.samples is not None:
            if us < self.us:
                self.samples.clear()
            elif us == self.us and self.samples:
                self.samples.pop()
            self.samples.append((us, x, y))
        self.x, self.y, self.us = x, y, us
        if self.files_view is not None:
            # Follow every new extreme at a fixed gap. A reversal has to
            # cross the band before the grid moves in the other direction.
            self.page_x = max(x - PAGE_JITTER_PX, min(self.page_x, x + PAGE_JITTER_PX))

    def horizontal(self):
        dx, dy = self.x - self.x0, self.y - self.y0
        return self.dragged and dx != 0 and abs(dx) >= PAGE_DOMINANCE * abs(dy)

    def visual_offset(self, can_turn, pitch):
        if self.axis != 'x':
            return 0
        distance = self.page_x - self.x0
        edge = max(-pitch, min(pitch, distance)) if can_turn else 0
        return round(edge + rubber_band(distance - edge))

    def scroll_position(self):
        distance = self.x - self.x0 if self.axis == 'x' else self.y - self.y0
        return self.scroll_origin + distance

    def scroll_velocity(self, us):
        if self.axis != self.scroll.axis or not self.samples:
            return 0.0
        vx, vy = self.velocity(us)
        speed, cross = (vx, vy) if self.axis == 'x' else (vy, vx)
        return speed if abs(speed) >= PAGE_DOMINANCE * abs(cross) else 0.0

    def velocity(self, release_us):
        if (not self.samples or release_us < self.us or
                release_us - self.us > FLICK_STALE_MS * 1000):
            return 0.0, 0.0
        window = [sample for sample in self.samples if release_us - sample[0] <= FLICK_SAMPLE_MS * 1000]
        if len(window) < 3 or window[-1][0] - window[0][0] < 16_000:
            return 0.0, 0.0
        start = window[0][0]
        times = [(sample[0] - start) / 1_000_000 for sample in window]
        mean = sum(times) / len(times)
        centered = [t - mean for t in times]
        variance = sum(t * t for t in centered)
        vx = sum(t * sample[1] for t, sample in zip(centered, window)) / variance
        vy = sum(t * sample[2] for t, sample in zip(centered, window)) / variance
        return vx, vy

    def release(self, us):
        if not self.dragged:
            return 'tap', 0, 0.0
        if self.axis != 'x' or not self.horizontal():
            return 'drag', 0, 0.0
        dx = self.x - self.x0
        delta = 1 if dx < 0 else -1
        vx, vy = self.velocity(us)
        travel = flick_travel(vx)
        if (vx * dx > 0 and abs(vx) >= max(FLICK_MIN_PX_S, PAGE_DOMINANCE * abs(vy)) and
                abs(dx + travel) >= PAGE_SWIPE):
            return 'fling', delta, travel
        return 'drag', delta if abs(dx) >= PAGE_SWIPE else 0, 0.0
