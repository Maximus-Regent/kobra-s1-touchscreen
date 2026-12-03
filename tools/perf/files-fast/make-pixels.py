"""Lift the design track's pure pixel routines for the in-process converter."""
from pathlib import Path

track = Path(__file__).resolve().parent
design = (track.parent.parent / 'design/app/thumbs.py').read_text()
functions = ('_bgrx', '_rgb', '_alpha_box', '_crop_box', '_flatten', '_canvas', '_corners')
target = track / 'app/files_thumb_pixels.py'
begin = target.read_text().split('# Pixel routines from the design prototype.')[0]
with target.open('w') as output:
    output.write(begin + '# Pixel routines from the design prototype.\n')
    for name in functions:
        definition = design.split(f'def {name}(', 1)[1].split('\n\ndef ', 1)[0]
        output.write(f'def {name}(' + definition.rstrip() + '\n\n\n')
