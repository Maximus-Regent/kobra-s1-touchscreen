"""Check the empty-bay worker against the lead's vectorized reference on packed frame 0."""
import copy
import json
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image


track = Path(__file__).resolve().parent.parent
out = track / 'perf' / 'empty-next'
sample = track / 'look' / 'pack_f000'
fixture = out / 'packed-fixture'
raw = out / 'reference-fixture'
sys.path[:0] = [str(track), str(track / 'tools')]
from hero_tint import empty_runs, generate
from heroimg import expected
from pack_frames import pack


shutil.copytree(sample, fixture, dirs_exist_ok=True)
man = json.loads((sample / 'manifest.json').read_text())
base = next(row for row in man['frames'] if row['index'] == 0)
man.update(frame_count=2, step_deg=180, frames=[base, dict(base, index=1)])
(fixture / 'manifest.json').write_text(json.dumps(man))

reference = copy.deepcopy(man)
row = reference['frames'][0]


def restore_png(name, size, mode, codec):
    dest = Path(name).with_name(Path(name).name.split('.', 1)[0] + '.png')
    (raw / dest).parent.mkdir(parents=True, exist_ok=True)
    payload = zlib.decompress((sample / name).read_bytes())
    Image.frombytes(mode, size, payload, 'raw', codec).save(raw / dest)
    return dest.as_posix()


for variant in ('light_on', 'light_off'):
    row[variant] = restore_png(row[variant], (320, 428), 'RGB', 'BGRX')
for info in row['spool_masks'].values():
    info['file'] = restore_png(info['file'], (info['w'], info['h']), 'L', 'L')
for info in row['empty_patches'].values():
    info['file'] = restore_png(info['file'], (info['w'], info['h']), 'RGBA', 'BGRA')

(raw / 'manifest.json').write_text(json.dumps(dict(reference, frame_count=1, frames=[row])))
repacked = out / 'repacked-fixture'
pack(raw, repacked, 'xrgb8888-zlib', 'a8-zlib', None, False)
for info in base['empty_patches'].values():
    assert (repacked / info['file']).read_bytes() == (sample / info['file']).read_bytes()
print('all ten empty-bay patches repack to the same zlib-9 bytes')

palette = (0xf2f2ee, 0x9ea6b4, 0x212721, 0x0086d6)
cache = out / 'worker-check'
assert empty_runs((None, 1, None, None)) == ('1', '34')
assert empty_runs((None, None, None, None)) == ('1234',)
maximum = 0
for bits in range(15):
    empty = {slot for slot in range(1, 5) if bits & (1 << (slot - 1))}
    colors = {slot: color for slot, color in enumerate(palette, 1) if slot not in empty}
    sig = ','.join(f'{colors[slot]:06x}' if slot in colors else '-' for slot in range(1, 5))
    generate(fixture, cache, sig)
    for variant in ('light_on', 'light_off'):
        cached = cache / sig.replace(',', '_') / variant / 'f000.z'
        pixels = Image.frombytes('RGB', (320, 428), zlib.decompress(cached.read_bytes()), 'raw', 'BGRX')
        target = expected(raw, 0, variant, colors, empty, reference)
        error = int(np.abs(np.asarray(pixels, dtype=np.int16) - target).max())
        maximum = max(maximum, error)
        assert error == 0, (empty, variant, error)
print(f'15 empty-slot combinations × 2 light states, max RGB difference vs heroimg.expected() = {maximum}')
