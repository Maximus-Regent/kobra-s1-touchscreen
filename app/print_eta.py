"""Stabilize the finish estimate while the latest telemetry keeps arriving."""
import math


class PrintETA:
    def __init__(self):
        self.job = None
        self.sample = None
        self.sample_at = 0.0
        self.finish = 0.0
        self.frozen = None
        self.minute = None
        self.remaining_minute = None

    def update(self, job, sample, remaining, paused, now, wall):
        remaining = max(0, remaining)
        new_job = self.job != job
        resuming = self.frozen is not None and not paused
        if new_job:
            self.job = job
            self.finish = now + remaining
            self.frozen = self.minute = self.remaining_minute = None
        elif resuming:
            self.finish = now + self.frozen
            self.frozen = self.minute = None
        elif not paused and self.sample != sample:
            if remaining > 0 and self.finish <= now:
                # A late usable estimate, or a job running past its estimate.
                self.finish = now + remaining
            else:
                weight = -math.expm1(-(now - self.sample_at) / 30)
                self.finish += weight * (now + remaining - self.finish)
        if new_job or self.sample != sample or paused or resuming:
            self.sample, self.sample_at = sample, now
        if paused and self.frozen is None:
            self.frozen = max(0, self.finish - now)
        left = self.frozen if paused else max(0, self.finish - now)
        done_at = wall + left
        minute = int(done_at // 60)
        # Require a real crossing before walking the clock across a minute boundary.
        if (self.minute is None or done_at < self.minute * 60 - 12
                or done_at >= (self.minute + 1) * 60 + 12):
            self.minute = minute
        remaining_minute = int(left // 60)
        if (self.remaining_minute is None or remaining_minute < self.remaining_minute
                or left >= (self.remaining_minute + 1) * 60 + 6):
            self.remaining_minute = remaining_minute
        return self.remaining_minute * 60, self.minute
