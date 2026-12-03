"""Turn the staged framebuffer dumps into lossless logical-panel screenshots."""
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image


def convert(directory):
    for path in sorted(directory.glob('design3d-*.bgra.z')):
        im = Image.frombytes('RGB', (800, 480), zlib.decompress(path.read_bytes()), 'raw', 'BGRX')
        im.transpose(Image.Transpose.ROTATE_180).save(directory / (path.name.removesuffix('.bgra.z') + '.png'))


def compare(directory):
    packs = Path(__file__).parent / 'packs'
    reference = packs / 'png' / 'light_on'
    mask_pack = packs / 'xrgb8888-zlib'
    manifest = json.loads((mask_pack / 'manifest.json').read_text())
    results = {}
    for index in (0, 17):
        tag = f'f{index:03d}'
        rgb = np.asarray(Image.open(reference / (tag + '.png')), dtype=np.int16)
        dark = (rgb.max(axis=2) > 0) & (rgb.max(axis=2) < 48)
        coverage = np.zeros(rgb.shape[:2], dtype=bool)
        for mask in manifest['frames'][index]['spool_masks'].values():
            a = np.frombuffer((mask_pack / mask['file']).read_bytes(), dtype=np.uint8).reshape(mask['h'], mask['w'])
            coverage[mask['y']:mask['y'] + mask['h'], mask['x']:mask['x'] + mask['w']] |= a > 0
        for path in sorted(directory.glob(f'design3d-*-{tag}.png')):
            actual = np.asarray(Image.open(path).crop((104, 52, 424, 480)), dtype=np.int16)
            diff = actual - rgb
            results[path.stem] = dict(exact_pct=round((diff == 0).all(axis=2).mean() * 100, 3),
                                      mean_absolute=round(np.abs(diff).mean(), 3),
                                      dark_mean_absolute=round(np.abs(diff[dark]).mean(), 3),
                                      max_absolute=int(np.abs(diff).max()),
                                      brighter_pixels=int((diff > 0).any(axis=2).sum()),
                                      darker_pixels=int((diff < 0).any(axis=2).sum()))
            if path.name.startswith(('design3d-a8-', 'design3d-argb8888-')):
                results[path.stem]['changed_outside_masks'] = int(((diff != 0).any(axis=2) & ~coverage).sum())
    (directory / 'pixel-comparison.json').write_text(json.dumps(results, indent=2) + '\n')


if __name__ == '__main__':
    directory = Path(sys.argv[1])
    convert(directory)
    if directory.name == 'formats':
        compare(directory)
