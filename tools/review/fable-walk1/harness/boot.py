"""Decode the boot player's pre-rendered Wi-Fi-wait frames (the player itself is an ARM binary and cannot run on the host)."""
from PIL import Image
A = '/home/z/kobra/scratch/integ/stack/L12-r5-shared/app/boot-assets/'
R = '/home/z/kobra/scratch/review/fable-walk1/'
base = Image.frombuffer('RGB', (800, 480), open(A + 'startup.raw', 'rb').read(), 'raw', 'BGRX', 0, 1)
status = open(A + 'status.raw', 'rb').read()
n = len(status) // (344 * 128 * 4)
sheet = Image.new('RGB', (1608, 488 * 3))
for i in range(n):
    tile = Image.frombuffer('RGB', (344, 128), status[i * 344 * 128 * 4:(i + 1) * 344 * 128 * 4], 'raw', 'BGRX', 0, 1)
    frame = base.copy()
    frame.paste(tile, (800 - 440 - 344, 480 - 176 - 128))
    frame = frame.rotate(180)
    frame.save(R + 'work/boot-%d.png' % i)
    sheet.paste(frame, ((i % 2) * 808, (i // 2) * 488))
sheet.save(R + 'work/sheets/boot.png')
print(n, 'status tiles')
