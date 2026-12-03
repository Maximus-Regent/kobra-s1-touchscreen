"""Decode the boot player's pre-rendered frames from the build under test (the player itself is an ARM binary)."""
import sys
from PIL import Image
A = sys.argv[1].rstrip('/') + '/boot-assets/'
R = '/home/z/kobra/scratch/review/fable-walk2/'
import os
print({f: os.path.getsize(A + f) for f in sorted(os.listdir(A))})
base = Image.frombuffer('RGB', (800, 480), open(A + 'startup.raw', 'rb').read()[:800 * 480 * 4], 'raw', 'BGRX', 0, 1)
status = open(A + 'status.raw', 'rb').read()
n = len(status) // (344 * 128 * 4)
for i in range(n):
    tile = Image.frombuffer('RGB', (344, 128), status[i * 344 * 128 * 4:(i + 1) * 344 * 128 * 4], 'raw', 'BGRX', 0, 1)
    frame = base.copy()
    frame.paste(tile, (800 - 440 - 344, 480 - 176 - 128))
    frame.rotate(180).save(R + 'work/boot-%d.png' % i)
print(n, 'status tiles')
