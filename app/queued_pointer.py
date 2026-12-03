"""An LVGL pointer backed by ordered evdev reports from the Kobra S1 touchscreen."""
from collections import deque
import fcntl
import logging
import os
import struct
import time

from ui_motion import TOUCH_MS


INPUT_EVENT = struct.Struct('@llHHi')
EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT, SYN_DROPPED = 0, 3
ABS_X, ABS_Y = 0, 1
ABS_MT_SLOT, ABS_MT_X, ABS_MT_Y, ABS_MT_ID = 0x2f, 0x35, 0x36, 0x39
BTN_TOUCH = 0x14a
EVIOCGRAB = 0x40044590
EVIOCSCLOCKID = 0x400445A0

log = logging.getLogger('ui')


class TouchReports:
    """Queue state at SYN_REPORT, with the primary MT slot owning the contact."""

    def __init__(self):
        self.queue = deque()
        self.slot = 0
        self.x = self.y = 0
        self.pressed = self.multitouch = self.dropped = False
        self.last = (0, 0, False)

    def feed(self, data):
        for seconds, micros, kind, code, value in INPUT_EVENT.iter_unpack(data):
            if kind == EV_SYN and code == SYN_DROPPED:
                self.dropped = True
                self.queue.append(None)
                self.pressed = False
            elif self.dropped:
                if kind == EV_SYN and code == SYN_REPORT:
                    self.dropped = False
                    self.last = self.x, self.y, False
                    self.slot = 0
            elif kind == EV_SYN and code == SYN_REPORT:
                sample = self.x, self.y, self.pressed
                if sample != self.last:
                    self.queue.append((*sample, seconds * 1_000_000 + micros))
                    self.last = sample
            elif kind == EV_ABS:
                if code == ABS_MT_SLOT:
                    self.slot = value
                elif self.slot == 0:
                    if code == ABS_MT_ID:
                        self.multitouch = True
                        self.pressed = value >= 0
                    elif code in (ABS_X, ABS_MT_X):
                        self.x = value
                    elif code in (ABS_Y, ABS_MT_Y):
                        self.y = value
            elif kind == EV_KEY and code == BTN_TOUCH and not self.multitouch:
                self.pressed = bool(value)


class QueuedPointer:
    def __init__(self, lv, display, width, height, wake_on_press, *, path='/dev/input/event0', grab=True):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            self.monotonic_reports = False
            try:
                fcntl.ioctl(self.fd, EVIOCSCLOCKID, struct.pack('@i', time.CLOCK_MONOTONIC))
                self.monotonic_reports = True
            except OSError:
                log.warning('Monotonic touchscreen timestamps unavailable. Rail navigation will use cuts.')
            if grab:
                fcntl.ioctl(self.fd, EVIOCGRAB, 1)
                log.info('touch grabbed pid=%d', os.getpid())
            self.indev = lv.indev_create()
            self.indev.set_type(lv.INDEV_TYPE.POINTER)
            self.indev.set_display(display)
            self.timer = self.indev.get_read_timer()
            self.timer.pause()
            self.timer.set_period(TOUCH_MS)
        except BaseException:
            self.close()
            raise

        self.reports = TouchReports()
        self.error = None
        self.press_timestamp_us = None
        self.on_report = None
        self.reject_press = None
        self.defer_read = None
        self.physical_down = self.swallow = False
        self.sample = (0, 0, False)
        self.timer_running = False
        native = lv._lvgl
        released, pressed = lv.INDEV_STATE.RELEASED.value, lv.INDEV_STATE.PRESSED.value

        @lv.ffi.callback('void(lv_indev_t *, lv_indev_data_t *)')
        def read(indev, data):
            notify = False
            us = None
            try:
                # Keep buffered moves and release behind the first visible press.
                deferred = self.defer_read is not None and self.defer_read()
                if not deferred and not self.reports.queue:
                    try:
                        raw = os.read(self.fd, INPUT_EVENT.size * 64)
                    except BlockingIOError:
                        raw = None
                    if raw == b'':
                        raise OSError('Touchscreen disconnected')
                    if raw:
                        self.reports.feed(raw)
                    data.continue_reading = bool(raw)
                if not deferred and self.reports.queue:
                    sample = self.reports.queue.popleft()
                    if sample is None:
                        # The kernel overflow invalidates the active contact. Reset
                        # LVGL before delivering a release so it cannot click it.
                        native.lv_indev_reset(indev, lv.ffi.NULL)
                        self.physical_down = self.swallow = False
                        self.sample = (*self.sample[:2], False)
                        data.continue_reading = False
                        notify = True
                    else:
                        x, y, down, us = sample
                        was_down = self.physical_down
                        if down and not was_down:
                            self.press_timestamp_us = us if self.monotonic_reports else None
                            self.swallow = wake_on_press()
                            if self.reject_press is not None:
                                self.swallow |= self.reject_press(us)
                        self.sample = x, y, down and not self.swallow
                        notify = not self.swallow
                        self.physical_down = down
                        if not down:
                            self.swallow = False
                        # Yield at both edges. Down must paint before draining more
                        # reports. Up can change the next contact's hit target.
                        data.continue_reading = down and was_down
            except OSError as error:
                self.error = error
                data.continue_reading = False
            x, y, down = self.sample
            # Match stock evdev calibration. LVGL applies the display rotation.
            data.point.x = max(0, min(width - 1, x * (width - 1) // width))
            data.point.y = max(0, min(height - 1, y * (height - 1) // height))
            data.state = pressed if down else released
            if notify and self.on_report is not None:
                self.on_report(None if us is None else (data.point.x, data.point.y, down, us))
            if down != self.timer_running:
                self.timer_running = down
                if down:
                    self.timer.reset()
                    self.timer.resume()
                else:
                    self.timer.pause()

        self.read_cb = read
        self.indev.set_read_cb(read)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
