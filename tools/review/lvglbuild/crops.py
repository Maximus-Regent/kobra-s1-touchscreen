# Side-by-side crops of >3 diff regions (tuned | stock), to judge if they are live values
import sys, os
from PIL import Image, ImageChops
d = sys.argv[1]
for step in sys.argv[2:]:
    a = Image.open(f"{d}/tuned_{step}.png").convert("RGB"); b = Image.open(f"{d}/stock_{step}.png").convert("RGB")
    m = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 3 else 0)
    # connected-ish: list rows/cols bands
    bb = m.getbbox()
    W = Image.new("RGB", (1600, 480)); W.paste(a, (0, 0)); W.paste(b, (800, 0)); W.save(f"{d}/pair_{step}.png")
    # list distinct clusters by 40px grid
    cells = set()
    px = m.load()
    for y in range(480):
        for x in range(800):
            if px[x, y]: cells.add((x // 40 * 40, y // 40 * 40))
    print(step, sorted(cells))
