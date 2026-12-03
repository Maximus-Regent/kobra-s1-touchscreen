"""Load converted thumbnails on the LVGL UI thread."""

import os
from functools import lru_cache

import lvgl as lv

from thumbs import HEADER, MAGIC, MAX_PIXELS, XRGB8888


class _Handle:
    __slots__ = ("descriptor", "pixels")

    def __init__(self, descriptor, pixels):
        self.descriptor = descriptor
        self.pixels = pixels


@lru_cache(maxsize=12)
def _load(path):
    with open(path, "rb") as f:
        header = f.read(HEADER.size)
        if len(header) != HEADER.size:
            raise ValueError("truncated thumbnail header")
        magic, cf, flags, w, h, stride, reserved = HEADER.unpack(header)
        if (magic, cf, flags, reserved) != (MAGIC, XRGB8888, 0, 0):
            raise ValueError("unsupported thumbnail header")
        if not (w and h and stride == w * 4 and w * h <= MAX_PIXELS):
            raise ValueError("invalid thumbnail dimensions or stride")
        size = stride * h
        blob = f.read(size + 1)
        if len(blob) != size:
            raise ValueError("incorrect thumbnail payload size")

    pixels = lv.ffi.from_buffer("uint8_t[]", blob)
    wrapper = lv.image_dsc()
    # Rinkhals registers wrappers in a strong global dictionary. The handle
    # owns this descriptor, so it can be released when neither cache nor UI
    # needs it.
    lv._objects.pop(wrapper._pointer, None)
    dsc = wrapper._pointer[0]
    dsc.header.magic, dsc.header.cf = magic, cf
    dsc.header.flags, dsc.header.reserved_2 = flags, reserved
    dsc.header.w, dsc.header.h, dsc.header.stride = w, h, stride
    dsc.data_size, dsc.data = size, pixels
    return _Handle(wrapper, pixels)


def load(path):
    """Load an immutable cache file and return its reusable image handle."""
    return _load(os.path.abspath(path))


def _release_image(event):
    image = event.get_current_target_obj()
    handle = image._thumb_handle
    lv._lvgl.lv_image_cache_drop(handle.descriptor._pointer)
    del image._thumb_handle
    lv._objects.pop(image._pointer, None)


def show(parent, x, y, handle):
    """Attach an unstyled, non-clickable, 1:1 thumbnail to an LVGL parent."""
    image = lv.image(parent)
    image.remove_style_all()
    image.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    image.set_pos(x, y)
    image._thumb_handle = handle
    image.add_event_cb(_release_image, lv.EVENT_CODE.DELETE, None)
    lv._lvgl.lv_image_set_src(image._pointer, handle.descriptor._pointer)
    return image
