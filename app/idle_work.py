"""One-shot deadlines for maintenance on the UI thread."""

from math import ceil, isfinite
from time import monotonic


class IdleDeadline:
    def __init__(self, lv, callback):
        self.timer = lv.timer_create(self._fire, 1, None)
        self.timer.pause()
        self.callback = callback
        self.at = None

    def arm(self, at):
        if self.at != at:
            self.at = at
            self.timer.set_period(max(1, ceil((at - monotonic()) * 1000)))
            self.timer.reset()
            self.timer.resume()

    def pause(self):
        if self.at is not None:
            self.at = None
            self.timer.pause()

    def _fire(self, _timer):
        self.pause()
        self.callback(monotonic())


class GlyphIdle:
    def __init__(self, lv, app, motion, protect):
        self.app = app
        self.motion = motion
        self.deadline = IdleDeadline(lv, protect(self._when_idle))

    def schedule(self, now, blocked):
        at = self.app.glyph_warmup_at(now) if not blocked else float('inf')
        if isfinite(at):
            self.deadline.arm(at)
        else:
            self.deadline.pause()

    def _when_idle(self, now):
        app = self.app
        # Visibility and input can change between the update tick and this timer.
        if app.touching() or app.modal_open() or app.dimmed or app._wake_pending:
            return
        at = app.glyph_warmup_at(now)
        if now < at:
            if isfinite(at):
                self.deadline.arm(at)
            return
        warmup = app.glyph_warmup
        scanout = getattr(app.display_pipeline, 'scanout', None)
        if (self.motion.tracks or app.idle_input_pending() or getattr(scanout, 'busy', False)
                or (app.snapshots is not None and app.snapshots.transition is not None)):
            warmup.next_at = now + .2
        else:
            warmup.step()
        if warmup.jobs is not None:
            self.deadline.arm(warmup.next_at)
