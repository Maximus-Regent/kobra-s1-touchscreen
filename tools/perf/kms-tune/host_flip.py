"""Measure scanout software on packed host RAM with a scripted DRM device."""
from ctypes import CDLL
import os
from statistics import median
import time
from unittest.mock import patch

from test_ownership import Device, FFI, kms


def run(ffi, scanout, source, width, height):
    one_frame = width * height * 4
    move = ffi.memmove

    def rotated(src, dst, w, h, src_stride, dst_stride):
        if w == 800:
            move(dst, src, one_frame)
        else:
            for row in range(h):
                move(dst + row * dst_stride, src + row * src_stride, w * 4)

    for i in range(200):
        offset = 0 if width == 800 else i % 3 * 80
        scanout.write(rotated, source, offset, width, height, width * 4, True)
        scanout.wait_idle()


def measure(width, height):
    ffi = FFI()
    source = ffi.new('uint8_t[]', kms.SIZE)
    fb0 = bytearray(kms.SIZE)
    samples = []
    counter_path = os.environ.get('KMS_COUNT_LIB')
    counter = CDLL(counter_path) if counter_path else None
    for _ in range(1 if counter else 7):
        scanout = kms.Scanout(ffi, fb0)
        start = time.thread_time_ns()
        if counter is not None:
            counter.perf_lab_start()
        run(ffi, scanout, source, width, height)
        if counter is not None:
            counter.perf_lab_stop()
        samples.append((time.thread_time_ns() - start) / 200 / 1000)
        scanout.close()
    print(f'{width}x{height} {median(samples):.2f} µs CPU/frame '
          f'(range {min(samples):.2f}–{max(samples):.2f}, {len(samples)} × 200 frames)')


if __name__ == '__main__':
    with patch.object(kms, 'Display', Device), patch.object(kms, 'available_kib', return_value=90000), \
            patch.object(kms, 'cma_released_kib', return_value=32768, create=True), patch.object(kms.os, 'close'):
        shape = os.environ.get('KMS_SHAPE')
        if shape in (None, 'full'):
            measure(800, 480)
        if shape in (None, 'partial'):
            measure(96, 72)
