"""Isolated KMS probe: flip to an identical image and back on the locked panel."""
import atexit
import ctypes as ct
import os
from pathlib import Path
import signal

from bench_memory import require_headroom
from kms_display import Display


def install(lv, display):
    """Benchmark an atomic update per complete LVGL refresh."""
    require_headroom(extra_kib=6 * 1024)
    kms = Display()
    pages = []
    try:
        for _ in range(2):
            fb_id, pitch, data = kms.create_buffer()
            pointer = lv.ffi.from_buffer('uint8_t[]', data)
            pages.append((fb_id, pitch, data, pointer))
        with open('/dev/fb0', 'rb', buffering=0) as stock:
            old = stock.read(800 * 480 * 4)
        for _, pitch, data, _ in pages:
            for row in range(480):
                data[row * pitch:row * pitch + 3200] = old[row * 3200:(row + 1) * 3200]
        library = ct.CDLL(str(Path(__file__).with_name('fb_rotate.so')))
        signature = 'void(*)(const uint32_t*, uint32_t*, int, int, int, int)'
        rotate = lv.ffi.cast(signature, ct.cast(library.pipeline_rotate_180, ct.c_void_p).value)
        mirror = lv.ffi.cast(signature, ct.cast(library.pipeline_copy_rect, ct.c_void_p).value)
    except BaseException:
        os.close(kms.fd)
        raise

    def close():
        try:
            kms.restore()
            print('DRM rollback verified', flush=True)
        finally:
            for identifier, _, data, pointer in pages:
                lv.ffi.release(pointer)
                data.close()
                kms.library.drmModeRmFB(kms.fd, identifier)
            os.close(kms.fd)

    atexit.register(close)

    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)

    back = 0
    damage = []
    failures = []

    @lv.ffi.callback('void(lv_display_t *, lv_area_t *, uint8_t *)')
    def flush(disp, area, pixels):
        nonlocal back
        try:
            if failures:
                return
            a = area[0]
            width, height = a.x2 - a.x1 + 1, a.y2 - a.y1 + 1
            x, y = 799 - a.x2, 479 - a.y2
            stride = lv._lvgl.lv_display_get_buf_active(disp).header.stride
            identifier, pitch, _, ptr = pages[back]
            rotate(lv.ffi.cast('uint32_t *', pixels), lv.ffi.cast('uint32_t *', ptr + y * pitch + x * 4),
                   width, height, stride // 4, pitch // 4)
            damage.append((x, y, width, height))
            if lv._lvgl.lv_display_flush_is_last(disp):
                kms.flip(identifier)
                _, other_pitch, _, other_ptr = pages[1 - back]
                for x, y, width, height in damage:
                    mirror(lv.ffi.cast('uint32_t *', ptr + y * pitch + x * 4),
                           lv.ffi.cast('uint32_t *', other_ptr + y * other_pitch + x * 4),
                           width, height, pitch // 4, other_pitch // 4)
                damage.clear()
                back = 1 - back
        except BaseException as error:
            failures.append(error)
        finally:
            lv._lvgl.lv_display_flush_ready(disp)

    display.set_flush_cb(flush)
    return (library, flush), failures


def probe():
    if Path('/tmp/panel.lock/owner').read_text().split()[0] != 'pipeline':
        raise RuntimeError('Pipeline must own the panel before a KMS probe')
    require_headroom(extra_kib=3 * 1024)

    def interrupted(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        display = Display()
    except (OSError, RuntimeError):
        print('DRM unavailable before changing scanout', flush=True)
        raise
    fb_id = None
    data = None
    try:
        fb_id, pitch, data = display.create_buffer()
        with open('/dev/fb0', 'rb', buffering=0) as stock:
            for row in range(480):
                data[row * pitch:row * pitch + 3200] = stock.read(3200)
        milliseconds = display.flip(fb_id)
        observed = display.read_crtc(display.original.crtc_id).buffer_id
        print('DRM flip', round(milliseconds, 3), 'ms; framebuffer', observed, 'expected', fb_id, flush=True)
        if observed != fb_id:
            raise RuntimeError('CRTC did not select the requested framebuffer')
    finally:
        try:
            display.restore()
            print('DRM rollback verified', flush=True)
        finally:
            if data is not None:
                data.close()
            if fb_id is not None:
                display.library.drmModeRmFB(display.fd, fb_id)
            os.close(display.fd)

    # Match a supervisor kill: the child exits with its active page and fd still
    # open. Keep the original CRTC state in the parent for immediate rollback.
    child = os.fork()
    if child == 0:
        try:
            temporary = Display()
            page, pitch, data = temporary.create_buffer()
            with open('/dev/fb0', 'rb', buffering=0) as stock:
                for row in range(480):
                    data[row * pitch:row * pitch + 3200] = stock.read(3200)
            temporary.flip(page)
        except BaseException:
            os._exit(1)
        os._exit(0)

    _, status = os.waitpid(child, 0)
    display.fd = os.open('/dev/dri/card0', os.O_RDWR | os.O_CLOEXEC)
    try:
        current = display.read_crtc(display.original.crtc_id)
        restored = current.mode_valid and current.buffer_id == display.original.buffer_id
        print('DRM after unexpected close', 'kernel restored fbdev' if restored else 'explicit rollback needed',
              flush=True)
        if os.waitstatus_to_exitcode(status) != 0:
            raise RuntimeError('Child DRM flip did not finish')
    finally:
        try:
            display.restore()
            print('DRM rollback verified after unexpected close', flush=True)
        finally:
            os.close(display.fd)


if __name__ == '__main__':
    probe()
