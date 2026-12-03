"""Compare the compressed alpha path with raw ARGB8888 on workstation libz."""
import ctypes
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace as NS


track = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(track))
ffi = NS(from_buffer=lambda kind, buffer: ctypes.addressof(ctypes.c_uint8.from_buffer(buffer)),
         new=lambda kind: NS(header=NS()), cast=lambda kind, address: address)
sys.modules['lvgl'] = NS(ffi=ffi, image_cache_is_enabled=lambda: False, point=lambda: None,
                         COLOR_FORMAT=NS(XRGB8888=NS(value=17), ARGB8888=NS(value=16), A8=NS(value=14)))
from hero3d import Hero3D


packs = track / 'perf' / 'packs'
os.environ['KOBRA_HERO_DIR'] = str(packs / 'a8-zlib')
hero = Hero3D(track, None, None, lambda: False, lambda: False, lambda: False)
assert hero.ok and hero.assets.mask_compressed
raw = json.loads((packs / 'argb-masks' / 'manifest.json').read_text())
count = 0
for index, (_, masks) in enumerate(hero.assets.frames):
    for slot, entry in enumerate(masks):
        if entry is None:
            continue
        path, _, _, w, h, size = entry
        buffer = hero.masks[index % 2][slot]
        buffer.load_alpha(path, size, w, h, hero.inflater, hero.mask_alpha)
        raw_file = raw['frames'][index]['spool_masks'][str(slot + 1)]['file']
        expected = (packs / 'argb-masks' / raw_file).read_bytes()
        assert buffer.data[:4 * w * h] == expected, (index, slot)
        count += 1

try:
    buffer.load_alpha(path, size, w - 1, h, hero.inflater, hero.mask_alpha)
except ValueError:
    pass
else:
    raise AssertionError('mask with incorrect decoded length was accepted')
print(f'{count} compressed masks match raw ARGB8888 byte for byte; invalid decoded length rejected')
