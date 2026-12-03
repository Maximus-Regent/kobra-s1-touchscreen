"""Export the freshness follow-up against the frozen L8 pre-KMS layer."""
from difflib import unified_diff
from pathlib import Path


track = Path(__file__).resolve().parent
base = track.parent.parent / 'integ' / 'stack' / 'L8-pre-kms' / 'app'
candidate = track / 'fresh' / 'app'
with (track / 'PATCH-FRESH-DELTA.diff').open('w', encoding='utf-8', newline='\n') as patch:
    for name in ('instant_nav.py', 'main.py'):
        old = (base / name).read_text(encoding='utf-8').splitlines(keepends=True)
        new = (candidate / name).read_text(encoding='utf-8').splitlines(keepends=True)
        patch.writelines(unified_diff(old, new, 'a/' + name, 'b/' + name))
