from PIL import Image, ImageChops, ImageDraw
import os
for n in sorted(os.listdir('out-s1-render')):
    if not os.path.exists('out-s1-base/' + n):
        continue
    a = Image.open('out-s1-render/' + n).convert('RGB'); b = Image.open('out-s1-base/' + n).convert('RGB')
    for im in (a, b):
        ImageDraw.Draw(im).rectangle((560, 0, 660, 60), fill=0)   # clock
        ImageDraw.Draw(im).rectangle((330, 0, 560, 60), fill=0)   # temps
    d = ImageChops.difference(a, b)
    bb = d.getbbox()
    px = sum(1 for p in d.getdata() if max(p) > 24) if bb else 0
    print('%-28s %s %s' % (n, bb, px))
