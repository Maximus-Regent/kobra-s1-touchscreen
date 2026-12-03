"""Keep the two test copies isolated and record rail actions."""
import fcntl
import json
import os
from pathlib import Path
import signal
import time


def install(App, lv):
    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)

    def require_grab(device):
        handles = []
        for path in Path('/proc/self/fd').iterdir():
            try:
                if os.readlink(path) == '/dev/input/event0':
                    handles.append(int(path.name))
            except FileNotFoundError:
                pass
        if len(handles) != 1:
            raise RuntimeError(f'Expected one LVGL evdev descriptor, found {handles}')
        fcntl.ioctl(handles[0], 0x40044590, 1)

    old_nav = App.nav

    def nav(self, tab):
        start, cpu = time.monotonic_ns(), time.process_time_ns()
        self.lab_nav = (tab, start)
        old_nav(self, tab)
        print(json.dumps(dict(collect='nav', tab=tab, start_ns=start,
                              end_ns=time.monotonic_ns(), cpu_ns=time.process_time_ns() - cpu,
                              view=self.view)), flush=True)

    old_init = App.__init__

    def init(self):
        old_init(self)
        assert self.display_pipeline and self.display_pipeline.scanout
        self.lab_nav = None
        scanout = self.display_pipeline.scanout
        wait = scanout.device.wait
        queue = scanout.device.queue
        submitted = 0

        def cut_queue(fb_id):
            nonlocal submitted
            submitted = time.monotonic_ns()
            queue(fb_id)

        def cut_wait():
            stamp = wait()
            if self.lab_nav and scanout.pending is not None and submitted >= self.lab_nav[1]:
                tab, start = self.lab_nav
                expected = scanout.pages[scanout.pending][0]
                actual = scanout.device.read_crtc(scanout.device.original.crtc_id).buffer_id
                assert actual == expected, (actual, expected)
                print(json.dumps(dict(collect='baseline_cut', tab=tab, start_ns=start, present_ns=stamp)),
                      flush=True)
                self.lab_nav = None
            return stamp

        if not os.environ.get('KOBRA_KMS_MOTION'):
            scanout.device.wait = cut_wait
            scanout.device.queue = cut_queue
        print(json.dumps(dict(collect='app', view=self.view, mode=os.environ.get('KOBRA_KMS_MOTION'),
                              kms=True, motion_enabled=bool(getattr(self, 'motion', None)))), flush=True)

    App.__init__ = init
    App.nav = nav
    App.keep_stock_paused = lambda self: None
    lv.evdev_grab_device = require_grab
