"""Convert compressed panel capture files into upright PNGs on WSL."""
import sys
import zlib
from pathlib import Path

from PIL import Image


for name in sys.argv[1:]:
    path = Path(name)
    for capture in path.glob('*.bgra.z'):
        rgba = zlib.decompress(capture.read_bytes())
        frame = Image.frombytes('RGB', (800, 480), rgba, 'raw', 'BGRX')
        frame.transpose(Image.Transpose.ROTATE_180).save(capture.with_suffix('').with_suffix('.png'))
