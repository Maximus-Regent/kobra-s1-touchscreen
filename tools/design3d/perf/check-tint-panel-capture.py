"""Check baked pixels against the earlier ARM framebuffer blend captures."""
import zlib
from pathlib import Path

from PIL import Image, ImageChops


perf = Path(__file__).resolve().parent
cache = perf / 'tint-cache-check' / 'ffffff_20ff40_2080ff_ffa520' / 'light_on'
for frame in (0, 17):
    tag = f'f{frame:03d}'
    baked = Image.frombytes('RGB', (320, 428), zlib.decompress((cache / (tag + '.z')).read_bytes()), 'raw', 'BGRX')
    capture = Image.open(perf / 'formats' / f'design3d-argb8888-{tag}.png').crop((104, 52, 424, 480))
    error = max(hi for _, hi in ImageChops.difference(baked, capture).getextrema())
    print(tag, 'max absolute channel difference', error)
    assert error == 0
