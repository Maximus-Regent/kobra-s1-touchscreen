from PIL import Image, ImageChops
import sys
for a in ('render', 'base'):
    for rest, pr, box in (('d-files-rest', 'd-files-back-pressed', (646, 56, 710, 116)), ('d-move-rest', 'd-move-jog-pressed', (160, 180, 260, 250))):
        r = Image.open('out-s4-%s/%s.png' % (a, rest)).crop(box)
        p = Image.open('out-s4-%s/%s.png' % (a, pr)).crop(box)
        d = ImageChops.difference(r, p).getbbox()
        print(a, pr, 'changed' if d else 'unchanged', d)
