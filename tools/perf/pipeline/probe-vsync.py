"""Read-only test of fbdev and DRM vblank ioctls on the ARMv7 printer."""
import fcntl
import os
import struct
import time


def probe(device, request, argument):
    fd = os.open(device, os.O_RDONLY)
    try:
        previous = time.monotonic_ns()
        for _ in range(6):
            result = fcntl.ioctl(fd, request, argument)
            now = time.monotonic_ns()
            print(device, round((now - previous) / 1e6, 3), result.hex(), flush=True)
            previous = now
    except OSError as error:
        print(device, error, flush=True)
    finally:
        os.close(fd)


# FBIO_WAITFORVSYNC is _IOW('F', 0x20, __u32), with controller zero.
probe('/dev/fb0', 0x40044620, struct.pack('=I', 0))
# DRM_IOCTL_WAIT_VBLANK is _IOWR('d', 0x3a, union drm_wait_vblank).
# The ARMv7 union has 16 bytes. Request the next vblank on the primary CRTC.
probe('/dev/dri/card0', 0xc010643a, struct.pack('=IIII', 1, 1, 0, 0))
