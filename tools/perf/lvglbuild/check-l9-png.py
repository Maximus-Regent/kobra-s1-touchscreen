"""Exercise the r5 thumbnail decoder and inspect the LVGL source it creates."""

import ast
import ctypes
from pathlib import Path
import sys
from tempfile import TemporaryDirectory


root = Path(__file__).resolve().parent
l9 = root.parent.parent / 'integ/stack/L9-design-r5-port/app'
sys.path[:0] = [str(l9), str(Path.home() / 'design-host/pylv')]
import lvgl as lv
from thumb_cache import PngDecoder, image_descriptor


names = {'lv_image_set_src', 'set_src', 'set_bg_image_src', 'image_cache_resize', 'lv_image_cache_resize',
         'lv_image_decoder_open', 'lv_lodepng_init', 'lv_png_init'}
for path in sorted(l9.glob('*.py')):
    tree = ast.parse(path.read_bytes())
    for call in sorted((node for node in ast.walk(tree) if isinstance(node, ast.Call)),
                       key=lambda node: node.lineno):
        if getattr(call.func, 'attr', None) in names:
            print(f'{path.name}:{call.lineno} {ast.unparse(call)}')

sample = root / 'results/png-arm/oversize.png'
decoder = PngDecoder()
pixels, width, height = decoder.decode_path(sample)
descriptor = image_descriptor(lv, ctypes.addressof(pixels), width, height, lv.COLOR_FORMAT.ARGB8888)
assert (width, height, descriptor.data_size) == (512, 512, 1_048_576)
kind = lv._lvgl.lv_image_src_get_type(descriptor)
assert kind == lv.IMAGE_SRC.VARIABLE.value, kind
print(f'External libpng returned {descriptor.data_size} BGRA bytes. LVGL classified the source as VARIABLE.')

with TemporaryDirectory() as directory:
    bad = Path(directory) / 'invalid.png'
    bad.write_bytes(sample.read_bytes()[:64])
    try:
        decoder.decode_path(bad)
    except ValueError:
        print('External libpng rejected the malformed PNG.')
    else:
        raise AssertionError('Malformed PNG was accepted')
