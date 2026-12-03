"""Where does the strand's radiance go? Compare ref / black / white strand hi renders (display-referred 16-bit)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

hi = Path(sys.argv[1])
tag = sys.argv[2] if len(sys.argv) > 2 else 'f000'
for v in ('light_on', 'light_off'):
    def ld(k):
        im = Image.open(hi / f'fil_{v}_{k}_{tag}.png')
        a = np.asarray(im).astype(np.float64)
        return a[..., :3] / (65535.0 if a.max() > 255 else 255.0)
    ref, blk, wht = ld('ref'), ld('blk'), ld('wht')
    lum = lambda a: a @ np.array([0.2126, 0.7152, 0.0722])
    strand = np.abs(lum(wht) - lum(ref)) > 0.02
    if strand.sum() == 0:
        print(v, 'no strand pixels'); continue
    d = lum(wht) - lum(blk)
    dblk = lum(blk) - lum(ref)
    print(f'{v}: strand px {int(strand.sum())}')
    for name, arr in (('ref', lum(ref)), ('blk', lum(blk)), ('wht', lum(wht)), ('wht-blk', d), ('blk-ref', dblk)):
        s = arr[strand]
        print(f'  {name:8s} p50 {np.percentile(s, 50):.3f}  p90 {np.percentile(s, 90):.3f}  max {s.max():.3f}')
    core = strand & (d > np.percentile(d[strand], 75))
    print(f'  core(top quartile of wht-blk) px {int(core.sum())}: blk {lum(blk)[core].mean():.3f}  '
          f'wht {lum(wht)[core].mean():.3f}  ref {lum(ref)[core].mean():.3f}')
