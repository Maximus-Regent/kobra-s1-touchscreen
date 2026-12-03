"""Pack two existing app screenshots as physical-orientation XRGB8888."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
SHOTS = ROOT.parents[1] / 'design/after-proto'

for name, basename in (('home', 'r3-02-home.png'), ('filament', 'r3-19-filament.png')):
    with Image.open(SHOTS / basename) as shot:
        if shot.size != (800, 480):
            raise ValueError(f'wrong dimensions for {basename}: {shot.size}')
        pixels = shot.convert('RGB').transpose(Image.Transpose.ROTATE_180).tobytes('raw', 'BGRX')
    (ROOT / 'build' / f'{name}.raw').write_bytes(pixels)
