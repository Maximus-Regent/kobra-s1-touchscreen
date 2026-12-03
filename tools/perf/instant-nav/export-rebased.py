"""Export the capture gate, combined integration delta and rebased FX60 layer."""
from difflib import unified_diff
from pathlib import Path


track = Path(__file__).resolve().parent
stack = track / 'rebased'
nav_files = ('main.py', 'instant_nav.py', 'kms_display.py')


def export(name, base, changed, files):
    with (track / name).open('w', encoding='utf-8', newline='\n') as output:
        for relative in files:
            old, new = (stack / tree / relative for tree in (base, changed))
            existing = old.exists()
            before = old.read_text(encoding='utf-8').splitlines(keepends=True) if existing else []
            after = new.read_text(encoding='utf-8').splitlines(keepends=True)
            output.writelines(unified_diff(before, after, 'a/' + relative if existing else '/dev/null', 'b/' + relative))


export('PATCH-CAPTURE-GATE-DELTA.diff', 'hero', 'gate', nav_files)
export('PATCH-FRESH-HERO-CAPTURE-NOFLASH.diff', 'base', 'gate', nav_files)
export('PATCH-FRESH-HERO-CAPTURE-INTEG.diff', 'final-base', 'final-gate', nav_files)
export('PATCH-FX60-ON-CAPTURE-GATE.diff', 'gate', 'prime-ready',
       (*nav_files, 'ui_transition.py', 'ui_transition_rows.c', 'build-transition.sh'))
