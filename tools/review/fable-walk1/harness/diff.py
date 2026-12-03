import sys
from PIL import Image, ImageChops
R = '/home/z/kobra/scratch/review/fable-walk1/'
a, b = (Image.open(R + 'step-%s.png' % n).convert('RGB') for n in sys.argv[1:3])
box = (104, 60, 436, 480)
d = ImageChops.difference(a.crop(box), b.crop(box))
bb = d.getbbox()
print('hero diff bbox', bb, 'changed px', sum(1 for p in d.getdata() if max(p) > 24))
if bb and len(sys.argv) > 3:
    x0, y0, x1, y1 = bb[0] + box[0] - 20, bb[1] + box[1] - 20, bb[2] + box[0] + 20, bb[3] + box[1] + 20
    out = Image.new('RGB', ((x1 - x0) * 2 * 3 + 12, (y1 - y0) * 3))
    for i, im in enumerate((a, b)):
        out.paste(im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * 3, (y1 - y0) * 3), Image.LANCZOS), (i * ((x1 - x0) * 3 + 12), 0))
    out.save(R + 'work/sheets/' + sys.argv[3] + '.png')
    print('crop', (x0, y0, x1, y1))
