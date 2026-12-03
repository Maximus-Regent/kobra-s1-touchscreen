"""Wake the UI thread after a worker publishes state."""
import os
import select


class WakePipe:
    def __init__(self):
        self.fd, self.write_fd = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)

    def notify(self):
        try:
            os.write(self.write_fd, b'\0')
        except BlockingIOError:
            pass  # The full pipe already guarantees a wakeup.

    def drain(self):
        try:
            os.read(self.fd, 65536)
        except BlockingIOError:
            pass

    def wait(self, pointer_fd, drm_fd, delay_ms):
        fds = [self.fd]
        if pointer_fd is not None:
            fds.append(pointer_fd)
        if drm_fd is not None:
            fds.append(drm_fd)
        timeout = None if delay_ms == 0xffffffff else delay_ms / 1000
        return select.select(fds, [], [], timeout)[0]
