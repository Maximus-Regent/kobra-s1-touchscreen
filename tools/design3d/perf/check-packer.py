"""Check final-sized input, 16-bit conversion, and ARGB8888 mask byte order."""
import json
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

track = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(track / 'tools'))
from pack_frames import pack


with tempfile.TemporaryDirectory(dir=track / 'perf') as scratch:
    source, result = Path(scratch) / 'in', Path(scratch) / 'out'
    for name in ('light_on', 'light_off', 'spool'):
        (source / name).mkdir(parents=True)
    on = np.array([[[1, 37, 129], [223, 187, 31]]], dtype=np.uint8)
    off = np.array([[0x1234, 0xabc0]], dtype=np.uint16)
    alpha = np.array([[[255, 255, 255, 63], [255, 255, 255, 191]]], dtype=np.uint8)
    Image.fromarray(on).save(source / 'light_on/f000.png')
    Image.fromarray(off).save(source / 'light_off/f000.png')
    Image.fromarray(alpha).save(source / 'spool/s1_f000.png')
    Image.fromarray(alpha[:, :, 3]).save(source / 'spool/s2_f000.png')
    masks = {str(i): dict(file=f'spool/s{i}_f000.png', x=0, y=0, w=2, h=1) for i in (1, 2)}
    manifest = dict(version=2, width=2, height=1, frame_count=1, step_deg=360,
                    frames=[dict(index=0, spool_masks=masks)])
    (source / 'manifest.json').write_text(json.dumps(manifest))
    pack(source, result, 'xrgb8888-zlib', 'a8-zlib', None, False)
    out = json.loads((result / 'manifest.json').read_text())
    frame = out['frames'][0]
    assert (out['width'], out['height']) == (2, 1)
    raw = bytes((129, 37, 1, 255, 31, 187, 223, 255))
    assert (result / frame['light_on']).read_bytes() == zlib.compress(raw, 6)
    assert zlib.decompress((result / frame['light_off']).read_bytes()) == bytes((18, 18, 18, 255, 171, 171, 171, 255))
    assert out['version'] == 2 and out['mask_format'] == 'a8-zlib'
    for mask in frame['spool_masks'].values():
        assert mask['file'].endswith('.a8.z')
        assert (result / mask['file']).read_bytes() == zlib.compress(alpha[:, :, 3].tobytes(), 9)
        assert (mask['x'], mask['y'], mask['w'], mask['h']) == (0, 0, 2, 1)
print('RGB8 and mask bounds preserved, 16-bit grayscale converted, base zlib-6 and L/RGBA mask zlib-9 bytes match')
