"""sheet.py OUT step-a step-b step-c step-d : 2x2 contact sheet for reviewing (not a deliverable)."""
import sys
from PIL import Image, ImageDraw
R = '/home/z/kobra/scratch/review/fable-walk1/'
names = sys.argv[2:]
sheet = Image.new('RGB', (1608, 1008), (60, 0, 90))
for i, n in enumerate(names):
    im = Image.open(R + 'step-%s.png' % n)
    x, y = (i % 2) * 808, (i // 2) * 508
    sheet.paste(im, (x, y + 24))
    ImageDraw.Draw(sheet).text((x + 6, y + 6), 'step-' + n, fill=(255, 255, 0))
sheet.save(R + 'work/sheets/' + sys.argv[1] + '.png')
