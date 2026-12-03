"""Wake the UI thread after a worker publishes state."""
import os
import select


# Wake sources share one pipe. Keep the event bytes unique, including the
# stock-pause (0x83) and live-status (0x84) events in flight.
FILES_SOURCES_CHANGED = b'\x85'

GROWTH_READY = b'\x80'
GROWTH_INVALIDATED = b'\x81'
MEMORY_CHANGED = b'\x82'
STOCK_PAUSED = b'\x83'


class WakePipe:
    def __init__(self):
        self.fd, self.write_fd = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)

    def notify(self, event=b'\0'):
        try:
            os.write(self.write_fd, event)
        except BlockingIOError:
            pass  # The full pipe already guarantees a wakeup.

    def drain(self):
        try:
            return os.read(self.fd, 65536)
        except BlockingIOError:
            return b''

    def wait(self, pointer_fd, drm_fd, delay_ms):
        fds = [self.fd]
        if pointer_fd is not None:
            fds.append(pointer_fd)
        if drm_fd is not None:
            fds.append(drm_fd)
        timeout = None if delay_ms == 0xffffffff else delay_ms / 1000
        return select.select(fds, [], [], timeout)[0]
