"""Compare the L12 and L16 screenshots, ignoring the clock."""
import glob, os
from PIL import Image, ImageChops, ImageDraw
R = '/home/z/kobra/scratch/review/fable-walk1/'
out = []
for path in sorted(glob.glob(R + 'work/l16/step-*.png')):
    name = os.path.basename(path)
    a, b = Image.open(R + name).convert('RGB'), Image.open(path).convert('RGB')
    for im in (a, b):
        ImageDraw.Draw(im).rectangle((530, 8, 668, 56), fill=0)
    bb = ImageChops.difference(a, b).getbbox()
    if bb:
        out.append('%s %s' % (name, bb))
print(len(out), 'of', len(glob.glob(R + 'work/l16/step-*.png')), 'differ'); print('\n'.join(out))
