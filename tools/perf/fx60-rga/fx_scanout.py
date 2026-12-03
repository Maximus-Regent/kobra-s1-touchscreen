"""Use the pipeline's KMS pages and get frame timestamps from DRM events."""
import fcntl
import os
import select
import struct
import time

from kms_display import Display


class Scanout:
    def __init__(self, pipeline=None):
        self.pipeline = pipeline
        self.device = pipeline.device if pipeline is not None else Display()
        self.fd = self.device.fd
        self.pages = []
        self.pending = None
        self.front = None
        self.changed = False
        self.last_event_wake_ns = 0
        try:
            caps = bytearray(struct.pack('=QQ', 6, 0))  # DRM_CAP_TIMESTAMP_MONOTONIC
            fcntl.ioctl(self.fd, 0xc010640c, caps)
            if struct.unpack('=QQ', caps)[1] != 1:
                raise RuntimeError('Expected monotonic DRM timestamps')
            mode = self.device.original.mode
            self.period = round(1_000_000 * mode.htotal * mode.vtotal / mode.clock)
            if pipeline is not None:
                for identifier, data, pointer in pipeline.pages:
                    self.add_page(identifier, data)
            else:
                for _ in range(2):
                    identifier, pitch, data = self.device.create_buffer()
                    if pitch != 3200:
                        data.close()
                        raise RuntimeError('Unexpected DRM dumb buffer pitch')
                    self.add_page(identifier, data)
        except BaseException:
            self.close()
            raise

    def add_page(self, identifier, data):
        try:
            dma_fd = self.device.export_buffer(identifier)
        except BaseException:
            if self.pipeline is None:
                data.close()
                self.device.library.drmModeRmFB(self.fd, identifier)
            raise
        self.pages.append((identifier, data, dma_fd))

    def prepare(self):
        if self.pipeline is not None:
            if self.pipeline.damage:
                raise RuntimeError('Cannot acquire pages during an LVGL flush')
            self.pipeline.settle()
            self.front = self.pipeline.front
        return 0 if self.front is None else 1 - self.front

    def vblank(self):
        args = bytearray(struct.pack('=IIII', 1, 0, 0, 0))  # Current primary CRTC sequence.
        fcntl.ioctl(self.fd, 0xc010643a, args)
        _, sequence, sec, usec = struct.unpack('=IIII', args)
        return sequence, sec * 1_000_000_000 + usec * 1000

    def queue_page(self, index):
        if self.pending is not None or index == self.front:
            raise RuntimeError('Attempted to flip an unavailable DRM page')
        self.device.queue(self.pages[index][0])
        self.pending = index
        self.changed = True

    def event(self, wait=0):
        if self.pending is None or not select.select([self.fd], [], [], wait)[0]:
            return None
        self.last_event_wake_ns = time.monotonic_ns()
        data = os.read(self.fd, 4096)
        pos, flip = 0, None
        while pos + 8 <= len(data):
            kind, length = struct.unpack_from('=II', data, pos)
            if length < 8 or pos + length > len(data):
                raise RuntimeError('Malformed DRM event length')
            if kind == 2:
                if length < 32 or flip is not None:
                    raise RuntimeError('Unexpected DRM flip event')
                sec, usec, sequence = struct.unpack_from('=III', data, pos + 16)
                flip = sequence, sec * 1_000_000_000 + usec * 1000
            pos += length
        if pos != len(data):
            raise RuntimeError('Truncated DRM event')
        if flip is None:
            return None
        self.front, self.pending = self.pending, None
        if self.pipeline is not None:
            self.pipeline.front, self.pipeline.back = self.front, 1 - self.front
        return self.front, *flip

    def settle(self):
        if self.pending is not None and self.event(.15) is None:
            raise RuntimeError('Pending page flip timed out')

    def selected(self):
        actual = self.device.read_crtc(self.device.original.crtc_id).buffer_id
        if self.front is None or actual != self.pages[self.front][0]:
            raise RuntimeError(f'Unexpected DRM scanout framebuffer {actual}')
        return actual

    def reset(self):
        self.settle()
        if self.changed and self.pipeline is None:
            self.device.restore()
            self.front = None
        self.changed = False

    def close(self):
        try:
            self.reset()
        finally:
            for identifier, data, fd in self.pages:
                os.close(fd)
                if self.pipeline is None:
                    data.close()
                    self.device.library.drmModeRmFB(self.fd, identifier)
            self.pages.clear()
            if self.pipeline is None:
                os.close(self.fd)
