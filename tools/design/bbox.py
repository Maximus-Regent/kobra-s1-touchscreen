import sys
from PIL import Image
for p in sys.argv[1:]:
    im = Image.open(p).convert('RGB')
    g = im.convert('L').point(lambda v: 255 if v > 6 else 0)
    print(p.split('/')[-1], im.size, g.getbbox())
