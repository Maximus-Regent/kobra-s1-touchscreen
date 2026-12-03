"""Compare actual mask output with normal and additive RGB compositing."""
import json
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).parent
pack = root / 'packs' / 'xrgb8888-zlib'
data = json.loads((pack / 'manifest.json').read_text())
for frame in (0, 17):
    tag = f'f{frame:03d}'
    base = np.asarray(Image.open(root / 'packs' / 'png' / 'light_on' / f'{tag}.png'), dtype=np.float64)
    normal, additive, saturated_opacity = base.copy(), base.copy(), base.copy()
    coverage = np.zeros(base.shape[:2], dtype=bool)
    colors = ((255, 255, 255), (32, 255, 64), (32, 128, 255), (255, 165, 32))
    for i, color in enumerate(colors, 1):
        info = data['frames'][frame]['spool_masks'][str(i)]
        x, y, w, h = (info[k] for k in ('x', 'y', 'w', 'h'))
        a = np.frombuffer((pack / info['file']).read_bytes(), dtype=np.uint8).reshape(h, w, 1) / 255
        rect = np.s_[y:y+h, x:x+w]
        coverage[rect] |= a[:, :, 0] > 0
        normal[rect] = normal[rect] * (1 - a) + np.asarray(color) * a
        additive[rect] = np.minimum(255, additive[rect] + np.asarray(color) * a)
        saturated_opacity[rect] = saturated_opacity[rect] * (1 - a) + np.minimum(255, saturated_opacity[rect] + color) * a
    for fmt in ('a8', 'argb8888'):
        image = Image.open(root / 'formats' / f'design3d-{fmt}-{tag}.png').crop((104, 52, 424, 480))
        actual = np.asarray(image, dtype=np.float64)
        error = [round(np.abs(actual[coverage] - expected[coverage]).mean(), 2)
                 for expected in (normal, additive, saturated_opacity)]
        reduced = actual[coverage] - base[coverage]
        print(tag, fmt, 'mean error normal/additive/saturate-then-opacity', error,
              'min delta', reduced.min(), 'darkened > 1px', int((reduced < -1).any(axis=1).sum()))
