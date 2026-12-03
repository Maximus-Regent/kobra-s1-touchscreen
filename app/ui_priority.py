"""CFS priority for the UI main thread and native LVGL render threads."""
from collections import deque
import logging
import math
import os
import threading
import time

PRINTING = {'printing', 'paused'}
IDLE = {'standby', 'complete', 'cancelled', 'error'}
QUIESCENT = IDLE | {'idle', 'ready'}
CORE_HEATERS = ('extruder', 'heater_bed')
WINDOW = 10.0
# Leave room for watchdog wake and setpriority latency on the single core.
BOOST_TAIL = .55
BOOST_BUDGET = 1.85
MIN_BOOST = .02
LOG = logging.getLogger(__name__)


def _identity(tid):
    try:
        with open(f'/proc/self/task/{tid}/stat') as stream:
            return stream.read().rsplit(') ', 1)[1].split()[19]
    except (FileNotFoundError, ProcessLookupError, IndexError):
        return None


def heaters(status):
    available = (status.get('heaters') or {}).get('available_heaters')
    if not isinstance(available, list) or not all(isinstance(name, str) and name for name in available):
        return None
    return tuple(dict.fromkeys((*CORE_HEATERS, *available)))


def activity_mode(status, locally_active=False):
    if not status.get('online') or status.get('stale'):
        return 'unknown'
    job = (status.get('print_stats') or {}).get('state')
    if job in PRINTING:
        return 'print'
    timeout = (status.get('idle_timeout') or {}).get('state')
    timeout = timeout.lower() if isinstance(timeout, str) else None
    action = (status.get('mmu') or {}).get('action')
    if locally_active or timeout in PRINTING or (action and str(action).lower() != 'idle'):
        return 'active'
    configured = heaters(status)
    targets_known = configured is not None
    for name in configured or CORE_HEATERS:
        target = (status.get(name) or {}).get('target')
        if not isinstance(target, (int, float)) or not math.isfinite(target):
            targets_known = False
        elif target > 0:
            return 'active'
    firmware_ready = (status.get('webhooks') or {}).get('state') == 'ready'
    return 'idle' if job in IDLE and timeout in QUIESCENT and targets_known and firmware_ready else 'unknown'


class Foreground:
    def __init__(self, before):
        self.before = before
        self.tasks = {}
        self.capture()

    @staticmethod
    def snapshot():
        return {int(tid) for tid in os.listdir('/proc/self/task') if tid.isdecimal()}

    def capture(self):
        main = threading.main_thread().native_id
        workers = {thread.native_id for thread in threading.enumerate()} - {main}
        # Capture native UI tasks from LVGL import through the first frame.
        # Moonraker, thumbnails and the watchdog are Python background workers.
        tids = {main} | (self.snapshot() - self.before - workers)
        self.tasks = {tid: _identity(tid) for tid in tids}

    def set_nice(self, value):
        for tid, started in self.tasks.items():
            if started is not None and _identity(tid) == started:
                try:
                    os.setpriority(os.PRIO_PROCESS, tid, value)
                except ProcessLookupError:
                    pass  # The bound draw unit exited after the identity check.


class UiPriority:
    def __init__(self, *, boost=None, base=None, clock=time.monotonic, watchdog=True):
        self.enabled = True
        self.boost_enabled = os.environ.get('KOBRA_DYNAMIC_NICE') == '1' if boost is None else boost
        if base is None:
            try:
                base = int(os.environ.get('UI_NICE', '10'))
            except ValueError:
                base = 10
        self.base = base if 1 <= base <= 19 else 10
        self.clock = clock
        self.foreground = None
        self.condition = threading.Condition()
        self.mode = self.level = None
        self.started = self.deadline = None
        self.intervals = deque()
        self.watchdog = watchdog
        self.thread = None
        self.closed = False

    def bind(self, before):
        self.attach(Foreground(before))

    def attach(self, foreground):
        self.foreground = foreground
        self._set_nice(self.base)
        if self.watchdog and self.enabled and self.boost_enabled:
            self.thread = threading.Thread(target=self._watch, name='ui-priority', daemon=True)
            self.thread.start()

    def first_frame(self):
        with self.condition:
            self.foreground.capture()
            self._set_nice(self.level, force=True)

    def _set_nice(self, value, *, force=False):
        if self.level == value and not force:
            return True
        try:
            self.foreground.set_nice(value)
        except OSError:
            LOG.exception('Could not set UI priority %d, disabling interaction boosts', value)
            # Roll back any partial promotion. Dropping priority on our own
            # tasks works without CAP_SYS_NICE.
            self.foreground.set_nice(self.base)
            self.level = self.base
            self.enabled = False
            return False
        self.level = value
        return True

    def state(self, status, *, locally_active=False):
        self.set_mode(activity_mode(status, locally_active))

    def set_mode(self, mode):
        if not self.enabled or self.foreground is None:
            return
        if self.mode == mode:
            return
        with self.condition:
            self._end()
            self.mode = mode
            self._set_nice(0 if mode == 'idle' else self.base)

    def interaction(self):
        self._request(start=True)

    def extend(self):
        if self.started is not None:
            self._request(start=False)

    def _request(self, *, start):
        if not self.enabled or not self.boost_enabled or self.mode != 'print':
            return
        with self.condition:
            now = self.clock()
            self._expire(now)
            if self.started is None and not start:
                return
            cutoff = now - WINDOW
            while self.intervals and self.intervals[0][1] <= cutoff:
                self.intervals.popleft()
            used = sum(end - max(begin, cutoff) for begin, end in self.intervals)
            if self.started is not None:
                used += now - max(self.started, cutoff)
            duration = min(BOOST_TAIL, BOOST_BUDGET - used)
            if self.started is None:
                if duration < MIN_BOOST or not self._set_nice(0):
                    return
                self.started = now
                self.deadline = now + duration
                self.condition.notify()
            else:
                # Extensions never consume more than the remaining rolling budget.
                self.deadline = max(self.deadline, now + duration)

    def _expire(self, now):
        if self.deadline is not None and now >= self.deadline:
            self._end()

    def _end(self):
        if self.started is not None:
            self._set_nice(self.base)
            self.intervals.append((self.started, self.clock()))
            self.started = self.deadline = None

    def service(self):
        """Also enforce an overdue expiry before the UI begins another frame."""
        if self.deadline is not None and self.clock() >= self.deadline:
            with self.condition:
                self._expire(self.clock())

    def _watch(self):
        with self.condition:
            while not self.closed and self.enabled:
                now = self.clock()
                self._expire(now)
                if self.closed or not self.enabled:
                    break
                wait = None if self.deadline is None else max(0, self.deadline - now)
                self.condition.wait(wait)

    def close(self):
        with self.condition:
            self.closed = True
            self._end()
            if self.foreground is not None and self.enabled:
                self._set_nice(self.base)
            self.condition.notify()
        if self.thread is not None:
            self.thread.join()
