"""UI work policy derived from the Klipper state used by UiPriority."""
import os
import time


IDLE_CONFIRM_SECONDS = 10.0
LIVE_PERIOD = .5
BUSY_RETRY_SECONDS = .1


class PrintMode:
    def __init__(self):
        self.enabled = os.environ.get('KOBRA_PRINTMODE') != '0'
        self.lean = self.active = self.enabled
        self.idle_since = None
        self.shed_pending = False
        self.memory_event_at = 0.0
        self.memory_until = 0.0
        self.live_at = 0.0
        self.live_pending = False

    @property
    def speculative(self):
        return not (self.lean or self.active)

    def observe(self, activity, now, *, memory_event_at=0.0):
        """Close speculative admission immediately, even during a gesture."""
        self.active = self.enabled and activity != 'idle'
        if self.active:
            self.idle_since = None
        elif self.enabled and self.idle_since is None:
            self.idle_since = now
        if self.enabled and memory_event_at > self.memory_event_at:
            self.memory_event_at = memory_event_at
            self.memory_until = now + IDLE_CONFIRM_SECONDS
            self.shed_pending = True

    def lean_requested(self, now=None):
        """Cache admission is stricter than the visual and scheduling policy."""
        if now is None:
            now = time.monotonic()
        return not self.speculative or self.shed_pending or now < self.memory_until

    def target(self, now):
        return self.active or (self.lean and (
            self.idle_since is None or now < self.idle_since + IDLE_CONFIRM_SECONDS))

    def switch(self, lean):
        self.lean = lean
        self.shed_pending |= lean
        self.live_at = 0.0
        self.live_pending = False

    def allow_live(self, now, *, immediate=False):
        if self.lean and now < self.live_at and not immediate:
            self.live_pending = True
            return False
        self.live_pending = False
        self.live_at = now + LIVE_PERIOD
        return True

    def deadline(self, now, *, busy):
        deadline = float('inf')
        if self.lean != self.target(now) or self.shed_pending:
            deadline = now + BUSY_RETRY_SECONDS
        if self.lean and self.idle_since is not None:
            rich_at = self.idle_since + IDLE_CONFIRM_SECONDS
            if rich_at > now:
                deadline = min(deadline, rich_at)
        if now < self.memory_until:
            deadline = min(deadline, self.memory_until)
        if self.live_pending and not busy:
            deadline = min(deadline, self.live_at)
        return deadline
