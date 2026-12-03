"""Export the track-only source diff, with a separate pre-READY prototype."""
import difflib
from pathlib import Path
import sys


root = Path(__file__).resolve().parent
integ = root.parent.parent / 'integ'
target = 'PATCH-INTEG.diff' if sys.argv[1:] == ['--final'] else 'PATCH.diff'
assert target != 'PATCH-INTEG.diff' or (integ / 'READY').is_file()
parts = []
for name in ('main.py', 'ui_motion.py', 'touch_gesture.py', 'queued_pointer.py'):
    before = root / 'base' / name
    after = root / 'app' / name
    if not after.exists():
        continue
    if target == 'PATCH-INTEG.diff' and before.exists():
        assert before.read_bytes() == (integ / 'app' / name).read_bytes(), f'base changed: {name}'
    old = before.read_text(encoding='utf-8').splitlines(keepends=True) if before.exists() else []
    new = after.read_text(encoding='utf-8').splitlines(keepends=True)
    parts.extend(difflib.unified_diff(old, new, f'a/{name}' if before.exists() else '/dev/null', f'b/{name}'))
(root / target).write_text(''.join(parts), encoding='utf-8', newline='\n')
print(root / target)
