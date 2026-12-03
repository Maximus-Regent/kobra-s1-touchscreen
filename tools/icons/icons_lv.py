"""Load native-size icon sources for the Rinkhals LVGL 9 cffi binding."""
import json
import os

import lvgl as lv

FORMAT = "A8"  # Set to "ARGB" to use the straight-alpha ARGB8888 pack.
_PACKS = {"A8": ("icons", 0x0E), "ARGB": ("icons_argb", 0x10)}
_MAGIC = 0x19
_directory = os.path.dirname(__file__)
_loaded = {}


def load():
    """Load and retain the selected pack and its LVGL image descriptors."""
    mode = FORMAT
    if mode in _loaded:
        return

    stem, color_format = _PACKS[mode]
    with open(os.path.join(_directory, stem + ".json"), encoding="utf-8") as file:
        index = json.load(file)
    with open(os.path.join(_directory, stem + ".pack"), "rb") as file:
        pixels = file.read()

    buffer = lv.ffi.from_buffer("const uint8_t[]", pixels)
    base = lv.ffi.cast("const uint8_t *", buffer)
    descriptors = {}
    for name, entry in index.items():
        descriptor = lv.image_dsc()
        source = descriptor._pointer[0]
        source.header.magic = _MAGIC
        source.header.cf = color_format
        source.header.w = entry["w"]
        source.header.h = entry["h"]
        source.header.stride = entry["stride"]
        source.data_size = entry["stride"] * entry["h"]
        source.data = base + entry["off"]
        descriptors[name] = descriptor

    # LVGL retains both the descriptor and data pointers.
    _loaded[mode] = (pixels, buffer, descriptors)


def icon(parent, name, size, color_hex):
    """Create an LVGL image using the selected pack and a 0xRRGGBB color."""
    load()
    _, _, descriptors = _loaded[FORMAT]
    pointer = descriptors[f"{name}_{size}"]._pointer
    image = lv.image(parent)
    image.remove_style_all()
    image.remove_flag(lv.OBJ_FLAG.CLICKABLE)
    lv._lvgl.lv_image_set_src(image._pointer, pointer)
    image.set_style_image_recolor(lv.color_hex(color_hex), 0)
    image.set_style_image_recolor_opa(255, 0)
    image.set_size(pointer[0].header.w, pointer[0].header.h)
    return image
