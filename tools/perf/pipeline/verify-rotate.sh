#!/usr/bin/env bash
set -eu
cd /home/z/kobra/scratch/perf/pipeline
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra 'cd /tmp/pipeline && python -' <<'PY'
from ctypes import CDLL, POINTER, c_int, c_uint32

library = CDLL('./fb_rotate.so')
rotate = library.pipeline_rotate_180
rotate.argtypes = (POINTER(c_uint32), POINTER(c_uint32), c_int, c_int, c_int, c_int)
rotate.restype = None
for width, height in ((1, 1), (7, 5), (16, 2), (17, 3), (31, 4), (304, 63), (800, 480)):
    src_stride, dst_stride = width + 4, width + 3
    src_size = src_stride * height
    src = (c_uint32 * src_size)(*((p * 97 + 37) ^ 0x123456 for p in range(src_size)))
    dst = (c_uint32 * (dst_stride * height))()
    rotate(src, dst, width, height, src_stride, dst_stride)
    for y in range(height):
        assert list(dst[y * dst_stride : y * dst_stride + width]) == list(
            reversed(src[(height - 1 - y) * src_stride : (height - 1 - y) * src_stride + width]))
        assert not any(dst[y * dst_stride + width : (y + 1) * dst_stride])
    print(width, height, 'passed', flush=True)
PY
