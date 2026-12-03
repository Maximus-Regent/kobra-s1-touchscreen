#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
python3 - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image
from pack_turntable import pack
from png_neighborhood import PngNeighborhood
from turntable import Turntable

source = Path('../../../project/model3d/device/kobra_combo/light_off')
source = source.resolve()
pngs = sorted(source.glob('f[0-9][0-9][0-9].png'))
assert pngs
formats = {'argb8888': 4, 'rgb888': 3, 'rgb565': 2}
for fmt, bpp in formats.items():
    packed = Path(f'turntable-assets/{fmt}.raw')
    assert packed.stat().st_size == len(pngs) * 304 * 404 * bpp
    print(fmt, packed.stat().st_size)
with Image.open(pngs[0]) as png:
    rgba = png.convert('RGBA')
    expected = rgba.tobytes('raw', 'BGRA')
    print('First frame alpha bounds', rgba.getchannel('A').getextrema())
with open('turntable-assets/argb8888.raw', 'rb') as packed_file:
    assert packed_file.read(len(expected)) == expected
loader = PngNeighborhood(None, source, len(pngs), 304, 404)
try:
    index, pixels, _ = loader.worker.submit(loader._decode, 0).result()
    assert index == 0 and bytes(pixels) == expected
finally:
    loader.worker.shutdown()
print(f'{len(pngs)} frames per pack, ARGB bytes match the source frame')
with TemporaryDirectory(dir='.') as temporary:
    native = Path(temporary) / 'frame.raw'
    pack(source, native, 304, 404, 'xrgb8888', '#000000', len(pngs))
    assert native.read_bytes() == expected  # The first trial frame is opaque.

# Discarded ranges must never touch a page containing any retained frame.
import mmap
from types import SimpleNamespace

for index in range(len(pngs)):
    discarded = []
    helper = Turntable.__new__(Turntable)
    helper.count = len(pngs)
    helper.frame_bytes = 304 * 404 * 4
    helper.data = SimpleNamespace(madvise=lambda _, start, length: discarded.append((start, start + length)))
    helper.trim(index)
    for start, end in discarded:
        assert start % mmap.PAGESIZE == end % mmap.PAGESIZE == 0
        assert start < end <= helper.frame_bytes * helper.count
        for offset in range(-2, 3):
            retained = (index + offset) % helper.count * helper.frame_bytes
            assert end <= retained or start >= retained + helper.frame_bytes
print('Five-angle trimming protects all retained frames, including wraparound')
PY
