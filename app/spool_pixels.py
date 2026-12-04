"""Precompose spool masks and cache the optional LVGL image sources."""
from collections import OrderedDict
import ctypes
from functools import lru_cache
import logging
from pathlib import Path

import lvgl as lv

from hero_codec import library
from ui_type import DARK_BODY, DARK_RIM, SILVER, hsl, rgb


SPOOL_SIZES = (28, 32, 40, 48, 56, 88)
SPOOL_PLANES = 10
CACHE_BYTES = 256 * 1024
log = logging.getLogger('ui.spool')
_offsets = {size: sum(s * s * SPOOL_PLANES for s in SPOOL_SIZES if s < size) for size in SPOOL_SIZES}
_images = OrderedDict()
_bytes = 0


def cached_bytes():
    return _bytes


def shed():
    # Widgets retain their visible and pressed descriptors and backing pixels.
    global _bytes
    _images.clear()
    _bytes = 0


@lru_cache(maxsize=1)
def spool_masks():
    data = Path(__file__).with_name('assets').joinpath('icons', 'spools.pack').read_bytes()
    if len(data) != SPOOL_PLANES * sum(size * size for size in SPOOL_SIZES):
        raise OSError('incompatible spool mask pack')
    return data


def preview_layers(size):
    """Return sheet-owned spool masks and fixed hub art for LVGL to tint."""
    n = size * size
    offset = _offsets[size]
    mask = memoryview(spool_masks())[offset:offset + SPOOL_PLANES * n]
    hub = bytearray(mask[6 * n:])
    hub[0::4], hub[2::4] = hub[2::4], hub[0::4]  # RGBA to LVGL's BGRA byte order.
    for plane in (2, 1, 4, 5, None):  # Body, winding, rim, rim highlight, fixed hub.
        pixels = hub if plane is None else mask[plane * n:(plane + 1) * n].tobytes()
        stride = size * (4 if plane is None else 1)
        buf = lv.ffi.new('uint8_t[]', bytes(pixels))
        dsc = lv.ffi.new('lv_image_dsc_t *')
        dsc.header.magic, dsc.header.cf = 0x19, 0x10 if plane is None else 0x0E
        dsc.header.w, dsc.header.h, dsc.header.stride = size, size, stride
        dsc.data_size, dsc.data = len(pixels), buf
        yield dsc, buf


@lru_cache(maxsize=1)
def native_recolor():
    lib = library()
    fn = getattr(lib, 'kobra_spool_bgra', None) if lib is not None else None
    if fn is None:
        log.warning('Native spool recolouring unavailable, using Python scalar fallback')
        return None
    fn.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32,
                   ctypes.c_int, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p)
    fn.restype = None
    return fn


def recolor_scalar(mask, n, base, dark, surfaces, buffers):
    """Scalar implementation used when the native codec cannot be loaded."""
    shade, lift, coverage, _, dark_rim, highlight = (mask[i * n:(i + 1) * n] for i in range(6))
    details = mask[6 * n:]
    flange, shine = rgb(DARK_RIM)[::-1], rgb(SILVER)[::-1]
    backgrounds = [rgb(surface)[::-1] for surface in surfaces]
    blanks = [bytes((*bg, 255)) for bg in backgrounds]
    pixels = [bytearray() for _ in buffers]
    for i, (value, alpha) in enumerate(zip(shade, coverage)):
        offset = 4 * i
        if not alpha:
            for out, blank in zip(pixels, blanks):
                out.extend(blank)
            continue
        r, g, b, a = details[offset:offset + 4]
        if dark:
            rim_alpha = min(dark_rim[i], alpha)
            gloss = min(highlight[i], rim_alpha)
            winding = lift[i] * 255
        shaded = []
        for c, f, hi, fixed in zip(base, flange, shine, (b, g, r)):
            if dark:
                tone = min(255, round(c + (winding + (f - c) * rim_alpha + (hi - f) * gloss) / alpha))
            else:
                tone = min(255, round(c * value * 255 / (200 * alpha)))
            mixed = (tone * (255 - a) + fixed * a + 127) // 255
            shaded.append(mixed * alpha)
        for out, bg in zip(pixels, backgrounds):
            out.extend((tone + c * (255 - alpha) + 127) // 255 for tone, c in zip(shaded, bg))
            out.append(255)
    for buf, pixels in zip(buffers, pixels):
        lv.ffi.buffer(buf, n * 4)[:] = bytes(pixels)


def _make_images(size, color, surfaces):
    n = size * size
    pack = spool_masks()
    offset = _offsets[size]
    dark = hsl(color)[2] < .3
    base = rgb(color)[::-1]
    if dark:
        base = tuple(max(c, floor) for c, floor in zip(base, rgb(DARK_BODY)[::-1]))
    buffers = [lv.ffi.new('uint8_t[]', n * 4) for _ in surfaces]
    if fn := native_recolor():
        mask = lv.ffi.from_buffer(pack)
        rest = int(lv.ffi.cast('uintptr_t', buffers[0]))
        pressed, down = (surfaces[1], int(lv.ffi.cast('uintptr_t', buffers[1]))) if len(surfaces) == 2 else (0, None)
        fn(int(lv.ffi.cast('uintptr_t', mask + offset)), n, int.from_bytes(bytes(base), 'little'),
           DARK_RIM, SILVER, dark, surfaces[0], rest, pressed, down)
    else:
        recolor_scalar(memoryview(pack)[offset:offset + SPOOL_PLANES * n], n, base, dark, surfaces, buffers)
    for buf in buffers:
        dsc = lv.ffi.new('lv_image_dsc_t *')
        dsc.header.magic, dsc.header.cf = 0x19, 0x11
        dsc.header.w, dsc.header.h, dsc.header.stride = size, size, size * 4
        dsc.data_size, dsc.data = n * 4, buf
        yield dsc, buf


def colored_spool(size, color, surface, pressed):
    """Return the resting and optional pressed image, sharing work on two misses."""
    global _bytes
    surfaces = (surface,) if pressed is None or pressed == surface else (surface, pressed)
    keys = [(size, color, bg) for bg in surfaces]
    misses = []
    for key in keys:
        if key in _images:
            _images.move_to_end(key)
        else:
            misses.append(key)
    if misses:
        images = tuple(_make_images(size, color, [key[2] for key in misses]))
        _images.update(zip(misses, images))
        _bytes += len(images) * size * size * 4
    rest = _images[keys[0]]
    down = _images[keys[1]] if len(keys) == 2 else None
    while _bytes > CACHE_BYTES:
        _, (dsc, _) = _images.popitem(last=False)
        _bytes -= dsc.data_size
    return rest, down
