"""crop.py OUT X0 Y0 X1 Y1 SCALE FILE... : enlarged crops side by side, for inspecting detail (work/sheets/OUT.png)."""
import os
import sys
from PIL import Image, ImageDraw
R = '/home/z/kobra/scratch/review/fable-walk3/'
out, x0, y0, x1, y1, scale = sys.argv[1], *map(int, sys.argv[2:7])
names = sys.argv[7:]
w, h = (x1 - x0) * scale, (y1 - y0) * scale
cols = min(len(names), max(1, 1600 // (w + 8)))
rows = (len(names) + cols - 1) // cols
sheet = Image.new('RGB', (cols * (w + 8), rows * (h + 24)), (60, 0, 90))
for i, n in enumerate(names):
    path = n if '/' in n else R + ('step-%s.png' % n if n[0].isdigit() else n + '.png')
    im = Image.open(path).convert('RGB').crop((x0, y0, x1, y1)).resize((w, h), Image.NEAREST)
    x, y = (i % cols) * (w + 8), (i // cols) * (h + 24)
    sheet.paste(im, (x, y + 20))
    ImageDraw.Draw(sheet).text((x + 4, y + 4), os.path.basename(path), fill=(255, 255, 0))
os.makedirs(R + 'work/sheets', exist_ok=True)
sheet.save(R + 'work/sheets/' + out + '.png')
