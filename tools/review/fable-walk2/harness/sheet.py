"""sheet.py OUT FILE... : 2-column contact sheet for reviewing (work/sheets/OUT.png; not a deliverable)."""
import os
import sys
from PIL import Image, ImageDraw
R = '/home/z/kobra/scratch/review/fable-walk2/'
names = sys.argv[2:]
rows = (len(names) + 1) // 2
sheet = Image.new('RGB', (1608, 508 * rows), (60, 0, 90))
for i, n in enumerate(names):
    path = n if '/' in n else R + ('step-%s.png' % n if n[0].isdigit() else n + '.png')
    im = Image.open(path).convert('RGB')
    x, y = (i % 2) * 808, (i // 2) * 508
    sheet.paste(im, (x, y + 24))
    ImageDraw.Draw(sheet).text((x + 6, y + 6), os.path.basename(path), fill=(255, 255, 0))
os.makedirs(R + 'work/sheets', exist_ok=True)
sheet.save(R + 'work/sheets/' + sys.argv[1] + '.png')
