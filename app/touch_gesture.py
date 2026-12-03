"""Classify raw contact samples and map a Files drag to one page at most."""
from collections import deque
from math import pi

from ui_motion import (DRAG_FILTER_BETA, DRAG_FILTER_HZ, EDGE_TRAVEL_PX, FLICK,
                       FLICK_MIN_PX_S, FLICK_SAMPLE_MS, FLICK_SAMPLES, FLICK_STALE_MS,
                       PAGE_DOMINANCE, PAGE_SWIPE, PAGE_TRAVEL_PX, TAP_SLOP)


class Contact:
    def __init__(self, x, y, us, files_view=None):
        self.x0, self.y0 = x, y
        self.x, self.y = x, y
        self.us = us
        self.files_view = files_view
        self.dragged = False
        self.filtered_x = x
        self.samples = deque([(us, x, y)], maxlen=FLICK_SAMPLES) if files_view is not None else None

    def move(self, x, y, us):
        if (x, y) == (self.x, self.y):
            return
        if not self.dragged:
            self.dragged = (x - self.x0) ** 2 + (y - self.y0) ** 2 >= TAP_SLOP ** 2
        if self.samples is not None:
            if us < self.us:
                self.samples.clear()
            elif us == self.us and self.samples:
                self.samples.pop()
            self.samples.append((us, x, y))
            if self.dragged:
                dt = (us - self.us) / 1_000_000
                if dt > 0:
                    # Speed-adaptive one-pole filter for display only. Use the
                    # current report; never buffer an edge or feed filtered data to hit testing.
                    cutoff_dt = DRAG_FILTER_HZ * dt + DRAG_FILTER_BETA * abs(x - self.x)
                    gain = 2 * pi * cutoff_dt / (1 + 2 * pi * cutoff_dt)
                    self.filtered_x += gain * (x - self.filtered_x)
                else:
                    self.filtered_x = x
            else:
                self.filtered_x = x
        self.x, self.y, self.us = x, y, us

    def horizontal(self):
        dx, dy = self.x - self.x0, self.y - self.y0
        return self.dragged and dx != 0 and abs(dx) >= PAGE_DOMINANCE * abs(dy)

    def visual_offset(self, can_turn):
        if not self.horizontal():
            return 0
        distance = self.filtered_x - self.x0
        # A saturated elastic mapping keeps the one retained page mostly visible.
        limit = PAGE_TRAVEL_PX if can_turn else EDGE_TRAVEL_PX
        return round(limit * distance / (limit + abs(distance)))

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

    def release(self, us, *, coast=True):
        if not self.dragged:
            return 'tap', 0, 0.0
        if not self.horizontal():
            return 'drag', 0, 0.0
        dx = self.x - self.x0
        delta = 1 if dx < 0 else -1
        if not coast:
            return 'drag', delta if abs(dx) >= PAGE_SWIPE else 0, 0.0
        vx, vy = self.velocity(us)
        # For cubic ease-out, v(0) = 3 * distance / duration.
        travel = vx * FLICK[0] / 3
        if (vx * dx > 0 and abs(vx) >= max(FLICK_MIN_PX_S, PAGE_DOMINANCE * abs(vy)) and
                abs(dx + travel) >= PAGE_SWIPE):
            return 'fling', delta, travel
        return 'drag', delta if abs(dx) >= PAGE_SWIPE else 0, 0.0
