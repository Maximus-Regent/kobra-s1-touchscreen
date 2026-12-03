"""Check the actual printer binding and turntable loader without opening the panel."""
import os
import statistics
import sys
import time
import zlib
from pathlib import Path

sys.path.insert(0, '/useremain/rinkhals/.current/opt/rinkhals/ui')
import lvgl as lv
from hero3d import Hero3D


lv.init()
hero = Hero3D('.', None, None, lambda: False, lambda: False, lambda: False)
assert hero.ok, 'valid turntable rejected'
times = []
for frame in range(hero.assets.count):
    bank = frame % 2
    for light in (False, True):
        before = time.perf_counter_ns()
        hero._read_base(frame, light, bank)
        times.append((time.perf_counter_ns() - before) / 1e6)
        asset = Path(hero.assets.frames[frame][0][light][0]).read_bytes()
        assert hero.base[bank].data == zlib.decompress(asset), (frame, light)
    if hero.assets.mask_compressed:
        for i, entry in enumerate(hero.assets.frames[frame][1]):
            if entry is None:
                continue
            path, _, _, w, h, size = entry
            mask = hero.masks[bank][i]
            mask.load_alpha(path, size, w, h, hero.inflater, hero.mask_alpha)
            pixels = mask.data[:4 * w * h]
            assert pixels[3::4] == zlib.decompress(Path(path).read_bytes())
            assert all(pixels[c::4] == b'\xff' * (w * h) for c in range(3))
print('validated both variants of', hero.assets.count, 'frames; native inflate', hero.inflater.native is not None,
      'median load ms', round(statistics.median(times), 3), flush=True)
os.environ['KOBRA_HERO_DIR'] = '/tmp/design3d/missing-hero-test'
missing = Hero3D('.', None, None, lambda: False, lambda: False, lambda: False)
assert not missing.ok and not missing.attach(None, 104, 52)
print('missing pack leaves hero unavailable', flush=True)
