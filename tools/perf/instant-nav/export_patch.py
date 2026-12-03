"""Export the source patch for the published integration snapshot."""
import difflib
from pathlib import Path


track = Path(__file__).resolve().parent
integ = track.parent.parent / 'integ'
if not (integ / 'READY').is_file():
    raise SystemExit('Integration READY is missing')
base = track / 'build' / 'ordered-base'

files = ('app.sh', 'fbdev_180.py', 'instant_fx.c', 'instant_nav.py', 'kobra-ui.sh',
         'kms_display.py', 'kms_restore.py', 'main.py')
with (track / 'PATCH-INTEG.diff').open('w', encoding='utf-8', newline='\n') as patch:
    for name in files:
        before, after = base / name, track / 'app' / name
        old = before.read_text(encoding='utf-8').splitlines(keepends=True) if before.is_file() else []
        new = after.read_text(encoding='utf-8').splitlines(keepends=True)
        patch.writelines(difflib.unified_diff(old, new, 'a/' + name if old else '/dev/null', 'b/' + name))
