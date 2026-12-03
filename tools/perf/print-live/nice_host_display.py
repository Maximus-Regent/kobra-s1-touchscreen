"""Host-only LVGL backends used by the exact-archive dispatch check."""
import os
import time
from types import SimpleNamespace


def use_headless_display(main, on_flush=None):
    lv = main.lv
    ffi, native = lv.ffi, lv._lvgl
    pixels = ffi.new('uint8_t[]', 800 * 480 * 4)

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, area, data):
        if on_flush is not None:
            on_flush(int(area.x2 - area.x1 + 1) * int(area.y2 - area.y1 + 1))
        native.lv_display_flush_ready(display)

    @ffi.callback('uint32_t (*)(void)')
    def ticks():
        return int(time.monotonic() * 1000) & 0xffffffff

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def idle_pointer(_indev, data):
        data.state = lv.INDEV_STATE.RELEASED.value

    def display():
        native.lv_tick_set_cb(ticks)
        result = lv.display_create(800, 480)
        native.lv_display_set_color_format(result._pointer, lv.COLOR_FORMAT.XRGB8888.value)
        result.set_buffers(pixels, None, len(pixels), lv.DISPLAY_RENDER_MODE.PARTIAL)
        result.set_flush_cb(flush)
        return result

    def pointer(app):
        read_fd, write_fd = os.pipe()
        indev = lv.indev_create()
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_display(app.disp)
        native.lv_indev_set_read_cb(indev._pointer, idle_pointer)

        def close():
            os.close(read_fd)
            os.close(write_fd)

        return SimpleNamespace(indev=indev, fd=read_fd, error=None, reports=SimpleNamespace(queue=()),
                               monotonic_reports=True,
                               close=close, contact_active=lambda: False)

    def noop(*args, **kwargs):
        pass

    def display_pipeline(app):
        return SimpleNamespace(drm_fd=None, flip_deadline=None, retry_deadline=None, mode='KMS page flip',
                               scanout=None, service=noop, retry=noop, present=noop, close=noop, resume_flushes=noop)

    lv.linux_fbdev_create = display
    lv.linux_fbdev_set_file = lv.display.set_rotation = noop
    main.App.create_pointer = pointer
    main.App.create_display_pipeline = display_pipeline
    main.ICONS = os.environ['PRINT_LIVE_HOST_ICONS']
