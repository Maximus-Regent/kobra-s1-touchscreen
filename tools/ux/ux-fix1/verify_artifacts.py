"""Validate the exported file digest and screenshot deliverables."""

from hashlib import sha256
from pathlib import Path
import re

from PIL import Image


root = Path(__file__).resolve().parents[1]
expected = (root / 'PATCH-UX1.diff.sha256').read_text().split()[0]
assert sha256((root / 'PATCH-UX1.diff').read_bytes()).hexdigest() == expected
report = (root / 'REPORT.md').read_text()
for link in re.findall(r'\]\(([^)]+\.png)\)', report):
    assert (root / link).is_file(), link
for side in ('before', 'after'):
    shots = sorted((root / 'shots' / side).glob('*.png'))
    assert shots, side
    for shot in shots:
        with Image.open(shot) as image:
            assert image.size == (800, 480), (shot, image.size)
            image.verify()
    print('%s: %d verified 800×480 PNGs' % (side, len(shots)))
checks = '\n'.join(p.read_text() for p in (root / 'work' / 'walk-after').glob('*.stdout'))
assert 'AssertionError' not in checks
print('%d LVGL text-fit measurements passed' % checks.count('    FIT '))
