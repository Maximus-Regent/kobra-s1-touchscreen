#!/usr/bin/env python3
"""Check native spool pixels against the old renderer and exercise cache ownership."""
import ctypes
import gc
import os
from pathlib import Path
import random
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

from host_app import require_hero_codec

ROOT = Path(__file__).resolve().parents[2]
os.environ['KOBRA_HERO_CODEC_LIB'] = str(require_hero_codec(ROOT))
sys.path[:0] = [os.environ['KOBRA_HOST_LVGL'], str(ROOT / 'app')]
import spool_pixels as spool
from memory_budget import MemoryBudget, LEAN_SHED, SOFT_SHED, register_asset_caches
from ui_type import DARK_BODY, DARK_RIM, SILVER, hsl, rgb


def legacy(mask, n, base, dark, surface):
    """The original per-surface Python path."""
    shade, lift, coverage, _, rim, highlight = (mask[i * n:(i + 1) * n] for i in range(6))
    details = mask[6 * n:]
    flange, shine, background = (rgb(color)[::-1] for color in (DARK_RIM, SILVER, surface))
    blank = bytes((*background, 255))
    pixels = bytearray()
    for i, (value, alpha) in enumerate(zip(shade, coverage)):
        if not alpha:
            pixels.extend(blank)
            continue
        r, g, b, a = details[4 * i:4 * i + 4]
        for c, f, hi, fixed, bg in zip(base, flange, shine, (b, g, r), background):
            if dark:
                rim_alpha = min(rim[i], alpha)
                gloss = min(highlight[i], rim_alpha)
                tone = min(255, round(c + (lift[i] * 255 + (f - c) * rim_alpha +
                                           (hi - f) * gloss) / alpha))
            else:
                tone = min(255, round(c * value * 255 / (200 * alpha)))
            tone = (tone * (255 - a) + fixed * a + 127) // 255
            pixels.append((tone * alpha + bg * (255 - alpha) + 127) // 255)
        pixels.append(255)
    return bytes(pixels)


def cases():
    rng = random.Random(8675309)
    for size in spool.SPOOL_SIZES:
        n = size * size
        offset = spool._offsets[size]
        mask = spool.spool_masks()[offset:offset + n * spool.SPOOL_PLANES]
        for color in (0, 1, 0x171717, 0x994400, 0x990000, 0x9a0000, 0xff0034, 0xeeeeee, 0xffffff):
            dark = hsl(color)[2] < .3
            base = rgb(color)[::-1]
            if dark:
                base = tuple(max(c, floor) for c, floor in zip(base, rgb(DARK_BODY)[::-1]))
            yield mask, n, base, dark, 0x121316, 0x2a2b35

    for dark in (False, True):
        # Every (coverage, detail alpha) pair, including transparent blocks.
        n = 256 * 256
        mask = bytearray(rng.randbytes(10 * n))
        mask[2 * n:3 * n] = b''.join(bytes([a]) * 256 for a in range(256))
        mask[6 * n + 3::4] = bytes(range(256)) * 256
        yield bytes(mask), n, (17, 117, 251), dark, 0x00ff80, 0xff0080
        for _ in range(256):
            # Odd sizes exercise the vector/scalar boundary.
            n = rng.randrange(1, 513)
            yield (rng.randbytes(10 * n), n, tuple(rng.randbytes(3)), dark,
                   rng.randrange(1 << 24), rng.randrange(1 << 24))


def check_pixels():
    native = spool.native_recolor()
    if native is None:
        raise AssertionError('spool symbol missing from the host hero codec')
    tested = 0
    for mask, n, base, dark, surface, pressed in cases():
        rest, down = (ctypes.create_string_buffer(4 * n) for _ in range(2))
        color = int.from_bytes(bytes(base), 'little')
        native(mask, n, color, DARK_RIM, SILVER, dark, surface, rest, pressed, down)
        assert rest.raw == legacy(mask, n, base, dark, surface)
        assert down.raw == legacy(mask, n, base, dark, pressed)
        native(mask, n, color, DARK_RIM, SILVER, dark, surface, rest, 0, None)
        assert rest.raw == legacy(mask, n, base, dark, surface)
        tested += n
    print(f'{tested:,} inputs match the legacy renderer for single and paired outputs')


def check_cache():
    def pixels(image):
        descriptor, backing = image
        return bytes(spool.lv.ffi.buffer(backing, descriptor.data_size))

    references = []
    for lib in (None, SimpleNamespace()):
        spool.shed()
        spool.native_recolor.cache_clear()
        with patch.object(spool, 'library', return_value=lib), patch.object(spool.log, 'warning') as warning:
            fallback = spool.colored_spool(28, 0x172838, 0x171717, 0x313131)
            spool.colored_spool(28, 0x172838, 0x010101, None)
            warning.assert_called_once()
        references.append(tuple(map(pixels, fallback)))
    spool.native_recolor.cache_clear()
    spool.shed()
    original = spool.colored_spool(28, 0x172838, 0x171717, 0x313131)
    assert references[0] == references[1] == tuple(map(pixels, original))
    assert spool.colored_spool(28, 0x172838, 0x171717, 0x171717)[1] is None
    for color in range(16):
        spool.colored_spool(88, color * 977, 0x171717, 0x313131)
        assert spool.cached_bytes() <= spool.CACHE_BYTES
    assert spool.cached_bytes() == (spool.CACHE_BYTES // (88 * 88 * 4)) * (88 * 88 * 4)
    assert spool.colored_spool(28, 0x172838, 0x171717, 0x313131)[0] is not original[0]

    held = spool.colored_spool(88, 0xc0ffee, 0x171717, 0x313131)
    reference = tuple(map(pixels, held))
    assert spool.colored_spool(88, 0xc0ffee, 0x171717, 0x313131)[0] is held[0]
    budget = MemoryBudget(lambda: False)
    app = SimpleNamespace(memory_budget=budget, lean_cache_shed=False, surfaces=Mock(copies={}),
                          screens={}, files_thumbs=Mock(ready_kib=0), glyph_warmup=Mock(shed=Mock(return_value=False)),
                          view=None)
    register_asset_caches(app, Mock(bytes=0), home='home', files='files')
    kib = budget.cache_costs_kib()['spool images']
    assert kib > 0
    assert budget.shed_caches(LEAN_SHED) == (True, 0)
    budget.level = SOFT_SHED
    assert budget.shed_caches(SOFT_SHED) == (True, kib)
    assert spool.cached_bytes() == 0
    gc.collect()
    assert tuple(map(pixels, held)) == reference
    print('Byte budget, eviction, pressure shedding and borrowed buffers passed')


if __name__ == '__main__':
    check_pixels()
    check_cache()
