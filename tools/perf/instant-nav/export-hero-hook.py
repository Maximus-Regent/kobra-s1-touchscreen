"""Export the generic hero hooks against the KMS stack plus freshness."""
from difflib import unified_diff
from pathlib import Path


track = Path(__file__).resolve().parent
base, app = (track / 'hero-hook' / name for name in ('base', 'app'))
with (track / 'PATCH-HERO-HOOK-DELTA.diff').open('w', encoding='utf-8', newline='\n') as patch:
    for name in ('instant_nav.py', 'main.py'):
        old = (base / name).read_text(encoding='utf-8').splitlines(keepends=True)
        new = (app / name).read_text(encoding='utf-8').splitlines(keepends=True)
        patch.writelines(unified_diff(old, new, 'a/' + name, 'b/' + name))
