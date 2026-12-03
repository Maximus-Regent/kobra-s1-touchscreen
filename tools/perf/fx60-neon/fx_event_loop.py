"""Wake on the LVGL evdev descriptor and on available display completions."""
import os
from pathlib import Path
import select


class InputEvents:
    def __init__(self, lv, touch):
        handles = []
        for path in Path('/proc/self/fd').iterdir():
            try:
                if os.readlink(path) == '/dev/input/event0':
                    handles.append(int(path.name))
            except FileNotFoundError:
                pass
        self.fd = handles[0] if len(handles) == 1 else None
        self.touch = touch
        if self.fd is None:
            touch.get_read_timer().set_period(8)
        else:
            touch.set_mode(lv.INDEV_MODE.EVENT)

    def wait(self, milliseconds, pipeline=None, motion=None):
        fds = [self.fd] if self.fd is not None else []
        scanout = pipeline.scanout if pipeline is not None else None
        drm = None
        if motion is not None and motion.active:
            fds.append(motion.ready_fd)
        elif scanout is not None and scanout.pending is not None:
            drm = scanout.device.fd
            fds.append(drm)
        timeout = max(0, int(milliseconds)) / 1000.0
        ready, _, _ = select.select(fds, [], [], timeout)
        if self.fd in ready:
            self.touch.read()
        if drm in ready and scanout is pipeline.scanout and (motion is None or not motion.active):
            pipeline.present()
