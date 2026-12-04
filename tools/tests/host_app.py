"""Shared LVGL fixture for the host App tests."""

from ctypes import CDLL
import os
from pathlib import Path
import sys


def require_hero_codec(repo):
    """Return the selected host codec only if this process can load its app ABI."""
    codec = os.environ.get('KOBRA_HERO_CODEC_LIB')
    path = (Path(codec) if codec else repo / 'native/hero_codec/build/libhero_codec.so').resolve()
    try:
        library = CDLL(str(path))
        for symbol in ('kobra_lz4_decode', 'kobra_lz4_encode', 'kobra_expand_mask'):
            getattr(library, symbol)
    except (OSError, AttributeError):
        raise SystemExit(f'Cannot load host hero codec at {path}. '
                         'Run bash native/hero_codec/build.sh --host-only or set '
                         'KOBRA_HERO_CODEC_LIB to a host build.') from None
    return path


def stage_app(work, base):
    """Link the app into a private directory, with main.py logging into it."""
    host_codec = require_hero_codec(base.parent)
    # Keep the host library available even if the test resets KOBRA_* overrides.
    (work / 'libhero_codec.so').symlink_to(host_codec)
    for item in base.iterdir():
        if item.name not in ('libhero_codec.so', 'main.py'):
            (work / item.name).symlink_to(item)
    text = (base / 'main.py').read_text()
    (work / 'main.py').write_text(text.replace("'/tmp/kobra-ui.log'", repr(str(work / 'app.log'))))


def host_lvgl(work, touch=None):
    """Import main.py against host LVGL with a memory framebuffer and an optional scripted pointer."""
    os.environ.setdefault('KOBRA_DIM_AFTER', '900')
    sys.path.insert(0, os.environ['KOBRA_HOST_LVGL'])
    sys.path.insert(1, str(work))
    import lvgl as lv

    ffi, lib = lv.ffi, lv._lvgl
    framebuffer = ffi.new('uint8_t[]', 800 * 480 * 4)

    @ffi.callback('void (*)(lv_display_t*, lv_area_t*, uint8_t*)')
    def flush(display, _area, _pixels):
        lib.lv_display_flush_ready(display)

    @ffi.callback('void (*)(lv_indev_t*, lv_indev_data_t*)')
    def read(_indev, data):
        x, y, down = touch() if touch is not None else (0, 0, False)
        data.point.x, data.point.y, data.state = x, y, int(down)

    def fbdev():
        display = lv.display_create(800, 480)
        lib.lv_display_set_color_format(display._pointer, 0x11)   # XRGB8888, as on the printer
        display.set_buffers(framebuffer, None, 800 * 480 * 4, lv.DISPLAY_RENDER_MODE.FULL)
        display.set_flush_cb(flush)
        return display

    def evdev(_kind, _path):
        indev = lv.indev_create()
        indev.set_type(lv.INDEV_TYPE.POINTER)
        indev.set_read_cb(read)
        return indev

    lv.linux_fbdev_create = fbdev
    lv.linux_fbdev_set_file = lambda *_: None
    lv.display.set_rotation = lambda *_: None
    lv.evdev_create = evdev
    lv.evdev_grab_device = lambda *_: None
    lv.evdev_set_calibration = lambda *_: None
    host_lvgl.keep = (framebuffer, flush, read)

    import moon
    import main
    from ui_priority import Foreground

    # A headless fixture has no printer services to yield to, and moving back
    # to nice 0 after dropping priority would need CAP_SYS_NICE.
    Foreground.set_nice = lambda *_: None
    moon.GCODES = str(work)
    main.App.reset_touch_axes = staticmethod(lambda: None)
    main.App.backlight = lambda *_: None
    main.App.reboot = lambda *_args, **_kwargs: None
    main.App.to_stock = lambda *_args, **_kwargs: None
    main.App.keep_stock_paused = lambda *_: None
    return main, moon, lv


if __name__ == '__main__':
    print(require_hero_codec(Path(__file__).resolve().parents[2]))
