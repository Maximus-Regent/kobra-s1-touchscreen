"""Stabilize the finish estimate while the latest telemetry keeps arriving."""
import math
import time


def print_percent(progress):
    return min(round(progress * 100), 99 if progress < 1 else 100)


def heat_percent(progress):
    return int(progress * 100)


def print_finishing(state, progress):
    return state == 'printing' and progress == 1


def home_print_phase(state, starting, heating):
    if state == 'paused':
        return 'Paused'
    if starting:
        return 'Heating' if heating else 'Starting'
    return 'Printing'


def home_progress(phase, progress, heat, time_left):
    if heat:
        name, current, target = heat
        progress = max(0, min(1, current / target)) if target > 0 else 0
        return phase, progress, '%d%%\nHeating %s' % (heat_percent(progress), name)
    if phase in ('Heating', 'Starting'):
        return phase, progress, 'Preparing print…'
    if phase == 'Printing' and print_finishing('printing', progress):
        return 'Finishing', progress, '%d%%\nPlease wait…' % print_percent(progress)
    return phase, progress, '%d%%\n%s left' % (print_percent(progress), time_left())


def _calendar_day(local):
    # Count Gregorian days before this year, plus the local day of the year.
    year = local.tm_year - 1
    return year * 365 + year // 4 - year // 100 + year // 400 + local.tm_yday


def finish_caption(minute, wall, *, hour24=False):
    """Describe the smoothed finish minute relative to the current local date."""
    now, finish = time.localtime(wall), time.localtime(minute * 60)
    days = _calendar_day(finish) - _calendar_day(now)
    if days == 1:
        day = ' tomorrow'
    elif 1 < days <= 6:
        day = ' ' + time.strftime('%a', finish)
    elif days > 6:
        day = f" {time.strftime('%b', finish)} {finish.tm_mday}"
    else:
        day = ''
    if hour24:
        clock = time.strftime('%H:%M', finish)
    else:
        hour = finish.tm_hour
        clock = f"{hour % 12 or 12}:{finish.tm_min:02d} {'AM' if hour < 12 else 'PM'}"
    return f'Time left · Ends{day} around {clock}'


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
