"""Decode the verified physical capture bundle into the r5 panel PNGs."""

import hashlib
from pathlib import Path
import sys
from zlib import decompress

from PIL import Image


SIZE = 800 * 480 * 4
run = Path(sys.argv[1]).resolve()
target = Path(sys.argv[2]).resolve()
runner = (run / 'runner.log').read_text()
if not (run / 'COMPLETED').is_file() or 'Deployed app restored (PID ' not in runner:
    raise RuntimeError('Verified panel restoration is required')

plan = Path((run / 'STAGE').read_text().strip()) / 'design-plan.txt'
expected = set()
for line in plan.read_text().splitlines():
    fields = line.split()
    if fields and fields[0] in ('shot', 'capture_hold', 'wake'):
        expected.add(fields[-1])
expected.update('r5-boot-' + name for name in ('starting', 'connecting', 'loading', 'handoff', 'first-home'))
frames = run / 'design-captures'
missing = expected - {p.name.removesuffix('.bgra.z') for p in frames.glob('*.bgra.z')}
if missing:
    raise RuntimeError('Missing physical r5 captures: ' + ', '.join(sorted(missing)))

target.mkdir(exist_ok=True, parents=True)
checksums = []
for name in sorted(expected | {'r5-01-first-frame'}):
    source = 'r5-boot-handoff' if name == 'r5-01-first-frame' else name
    pixels = decompress((frames / (source + '.bgra.z')).read_bytes())
    if len(pixels) != SIZE:
        raise RuntimeError(f'{source} is not a full 800×480 native frame')
    image = Image.frombytes('RGB', (800, 480), pixels, 'raw', 'BGRX')
    path = target / (name + '.png')
    pending = path.with_suffix('.next')
    image.transpose(Image.Transpose.ROTATE_180).save(pending, format='PNG')
    pending.replace(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    checksums.append(f'{digest}  {path.name}\n')
(run / 'CAPTURE-SHA256SUMS').write_text(''.join(checksums))
print(f'Published {len(checksums)} verified physical r5 PNGs')
