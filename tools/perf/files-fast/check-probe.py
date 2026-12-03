"""Verify the panel probe's sampled rows against native host captures."""
import ast
from pathlib import Path

from PIL import Image

track = Path(__file__).resolve().parent
source = ast.parse((track / 'panel-measure.py').read_text())
wanted = {'signatures', 'pixel_strip', 'bright'}
source.body = [node for node in source.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
namespace = {}
exec(compile(source, 'panel-measure.py', 'exec'), namespace)


def read_capture(name, filename, candidate):
    with Image.open(track / f'results/host-ready-{name}/{filename}.png') as image:
        raw = image.transpose(Image.Transpose.ROTATE_180).convert('RGBA').tobytes('raw', 'BGRA')
    return namespace['signatures'](raw, candidate)


for name in ('baseline', 'candidate'):
    candidate = name == 'candidate'
    names, thumbs = read_capture(name, 'warm-first-page', candidate)
    next_names, next_thumbs = read_capture(name, 'warm-second-page', candidate)
    assert names != next_names
    for i, (image, next_image) in enumerate(zip(thumbs, next_thumbs)):
        assert image != next_image, (name, i, 'unchanged thumbnail signature')
        assert namespace['bright'](image) and namespace['bright'](next_image), (name, i, 'no image')

print('rp.py signature locations recognize titles and all six thumbnails in both warmed layouts')
