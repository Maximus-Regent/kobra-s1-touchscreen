# crop.py IN X Y W H OUT [ZOOM]: 1:1 crop of a panel shot (+ a nearest-neighbour zoom next to it)
import sys
from PIL import Image
a = sys.argv
x, y, w, h = map(int, a[2:6])
im = Image.open(a[1]).convert('RGB').crop((x, y, x + w, y + h))
im.save(a[6])
if len(a) > 7:
    z = int(a[7])
    im.resize((w * z, h * z), Image.NEAREST).save(a[6].replace('-1x', '-%dx' % z))
print(a[6])
