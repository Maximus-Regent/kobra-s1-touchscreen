#!/usr/bin/env python3
"""Bake the R4 boot render to the printer's rotated XRGB8888 layout."""
import argparse
from pathlib import Path

from PIL import Image


track = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('source', type=Path, nargs='?',
                    default=track / '../../design/after-host/r4-47-startup.png')
parser.add_argument('destination', type=Path, nargs='?', default=track / 'app/startup.raw')
args = parser.parse_args()

with Image.open(args.source) as image:
    if image.size != (800, 480):
        parser.error('expected a native 800×480 render')
    panel_frame = image.convert('RGBA').transpose(Image.Transpose.ROTATE_180)
    args.destination.write_bytes(panel_frame.tobytes('raw', 'BGRA'))
