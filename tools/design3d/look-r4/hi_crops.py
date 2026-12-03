"""Side-by-side crops of the supersampled ref / black / white strand renders, with luminance printouts."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

hi, out = Path(sys.argv[1]), Path(sys.argv[2])
tag = sys.argv[3] if len(sys.argv) > 3 else 'f000'
box = tuple(int(v) for v in (sys.argv[4] if len(sys.argv) > 4 else '240,190,470,380').split(','))
tiles = []
for v in ('light_on',):
    for k in ('ref', 'blk', 'wht'):
        im = Image.open(hi / f'fil_{v}_{k}_{tag}.png')
        a = np.asarray(im).astype(np.float64)
        a = a[..., :3] / (65535.0 if a.max() > 255 else 255.0)
        c = a[box[1]:box[3], box[0]:box[2]]
        tiles.append(Image.fromarray(np.clip(c * 255 + .5, 0, 255).astype(np.uint8)).resize(
            ((box[2] - box[0]) * 2, (box[3] - box[1]) * 2), Image.NEAREST))
W = sum(t.width for t in tiles) + 8 * len(tiles)
sheet = Image.new('RGB', (W, tiles[0].height), (40, 0, 40))
x = 0
for t in tiles:
    sheet.paste(t, (x, 0)); x += t.width + 8
sheet.save(out)
print('saved', out)
