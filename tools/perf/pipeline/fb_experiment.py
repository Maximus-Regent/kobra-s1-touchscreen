"""Alternate flush implementations for the panel benchmark."""
import ctypes
import fcntl
import mmap
import os
import struct
from pathlib import Path


def install(lv, app, method, mode):
    if app.disp.get_color_format() not in (lv.COLOR_FORMAT.XRGB8888, lv.COLOR_FORMAT.XRGB8888.value):
        raise RuntimeError('requires XRGB8888')
    fb_sys = Path('/sys/class/graphics/fb0')
    if ((fb_sys / 'virtual_size').read_text().strip() != '800,480' or
            (fb_sys / 'stride').read_text().strip() != '3200' or
            (fb_sys / 'pan').read_text().strip() != '0,0'):
        raise RuntimeError('requires a packed, unpanned 800x480 framebuffer')
    fd = os.open('/dev/fb0', os.O_RDWR)
    wait_for_vsync = method.endswith('-vsync')
    method = method.removesuffix('-vsync')
    try:
        mapping = mmap.mmap(fd, 3200 * 480)
    finally:
        if not wait_for_vsync:
            os.close(fd)
    fb = lv.ffi.from_buffer('uint8_t[]', mapping)
    if method == 'neon':
        library = ctypes.CDLL(str(Path(__file__).with_name('fb_rotate.so')))
        address = ctypes.cast(library.pipeline_rotate_180, ctypes.c_void_p).value
        rotate = lv.ffi.cast('void(*)(const uint32_t*, uint32_t*, int, int, int, int)', address)

    @lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(disp, area, pixels):
        nonlocal wait_for_vsync
        try:
            a = area[0]
            width, height = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
            stride = lv._lvgl.lv_display_get_buf_active(disp).header.stride
            if mode == 'direct':
                pixels += a.y1 * stride + a.x1 * 4
            dst = fb + (479 - a.y2) * 3200 + (799 - a.x2) * 4
            if wait_for_vsync and width == 800 and height == 480:
                try:
                    fcntl.ioctl(fd, 0x40044620, struct.pack('=I', 0))
                except OSError as error:
                    os.close(fd)
                    wait_for_vsync = False
                    print(f'vsync wait failed: {error}', flush=True)
            if method == 'neon':
                rotate(lv.ffi.cast('uint32_t *', pixels), lv.ffi.cast('uint32_t *', dst),
                       width, height, stride // 4, 800)
            else:
                lv.draw_sw_rotate(pixels, dst, width, height, stride, 3200,
                                  lv.DISPLAY_ROTATION._180, lv.COLOR_FORMAT.XRGB8888)
        finally:
            lv._lvgl.lv_display_flush_ready(disp)

    app.disp.set_flush_cb(flush)
    # Keep the mmap, exported pointer, and native library alive for the callback.
    return mapping, fb, library if method == 'neon' else None, flush
