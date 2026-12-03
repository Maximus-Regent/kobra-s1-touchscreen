# Contact sheet: Lucide vs current Material icons, next to Inter labels, at panel sizes.
import json, sys
from PIL import Image, ImageDraw, ImageFont
A = '/home/z/kobra/scratch/design/assets/'
info = json.load(open(A + 'src-lucide/info.json'))
LU = A + 'src-lucide/lucide.ttf'
MI = A + 'src-fonts/MaterialIcons-Regular.ttf'
INTER = A + 'src-fonts/Inter-SemiBold.ttf'
names = sys.argv[1].split(',')
mat = dict(home=0xe88a, spool=0xe019, folder=0xe2c7, tune=0xe429, settings=0xe8b8, sun=0xe518, pause=0xe034,
           play=0xe037, stop=0xe047, menu=0xe5d2, back=0xe5cb, fwd=0xe5cc, again=0xe042, restart=0xe5d5,
           power=0xe8ac, info=0xe88e, delete=0xe872, load=0xe2c4, unload=0xe2c6, heat=0xe80e, move=0xe89f,
           sort=0xe164, close=0xe5cd, warn=0xe002, down=0xe5cf, check=0xe5ca, wifi=0xe63e)
sizes = [int(s) for s in sys.argv[2].split(',')]
cw = 120
im = Image.new('RGB', (cw * len(names), 60 + 70 * len(sizes) * 2), (0, 0, 0))
d = ImageDraw.Draw(im)
lab = ImageFont.truetype(INTER, 14)
for i, n in enumerate(names):
    x = i * cw
    d.text((x + 4, 4), n[:16], font=lab, fill=(150, 150, 150))
    for j, s in enumerate(sizes):
        y = 30 + j * 70
        d.rounded_rectangle((x + 6, y, x + cw - 6, y + 60), 12, fill=(0x1c, 0x1f, 0x24))
        code = int(info[n]['encodedCode'].strip(chr(92)), 16) if n in info else None
        if code:
            f = ImageFont.truetype(LU, s)
            d.text((x + 14, y + 30), chr(code), font=f, fill=(255, 255, 255), anchor='lm')
        t = ImageFont.truetype(INTER, 18)
        d.text((x + 16 + s + 4, y + 30), 'Ag', font=t, fill=(255, 255, 255), anchor='lm')
    if len(sys.argv) > 4:
        m = sys.argv[4].split(',')[i]
        for j, s in enumerate(sizes):
            y = 30 + (len(sizes) + j) * 70
            d.rounded_rectangle((x + 6, y, x + cw - 6, y + 60), 12, fill=(0x1c, 0x1f, 0x24))
            if m in mat:
                f = ImageFont.truetype(MI, s)
                d.text((x + 14, y + 30), chr(mat[m]), font=f, fill=(255, 255, 255), anchor='lm')
im.save(sys.argv[3])
print(sys.argv[3])
