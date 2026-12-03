"""Compare the four v2 frame-zero evidence shots with the renderer's reference."""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image


perf = Path(__file__).resolve().parent
track = perf.parent
pack = track.parents[1] / 'project' / 'model3d' / 'device' / 'kobra_printer'
sys.path.insert(0, str(track / 'tools'))
from heroimg import expected


run = perf / sys.argv[1]
release = json.loads((run / 'pack-manifest.json').read_text())
assert release['pack_id'] == json.loads((pack / 'manifest.json').read_text())['pack_id']
master = pack / release['packed_from']
w, h = release['width'], release['height']
capture = json.loads((run / 'widget-evidence.log').read_text())
assert capture['real_mmu'] == {'filament': 'Unknown', 'gate': -1}
result = {}
for state, light, color in (('rest-on', 'on', None), ('rest-off', 'off', None),
                            ('white', 'on', 'FFFFFF'), ('red', 'on', 'E53935')):
    actual = capture['captures'][state]
    assert (actual['light'], actual['color']) == (light, color)
    image = Image.open(perf / 'final' / f'design3d-home-printer-{state}.png').convert('RGB')
    pixels = np.asarray(image.crop((104, 52, 104 + w, 52 + h)), dtype=np.int16)
    ref = expected(master, 0, 'light_' + light, filament=int(color, 16) if color else None)
    difference = np.abs(pixels - ref)
    result[state] = dict(max_rgb_delta=int(difference.max()),
                         changed_pixels=int(np.count_nonzero(difference.any(axis=2))),
                         from_cache=actual['from_cache'])
(run / 'pixel-comparison.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
assert all(state['max_rgb_delta'] == 0 for state in result.values()), result
