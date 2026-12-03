"""Write an app-root unified patch and scope it to the tracked source files."""
import difflib
from pathlib import Path
import sys

before, after, output, *names = map(Path, sys.argv[1:])
with output.open('w', encoding='utf-8', newline='\n') as patch:
    for name in sorted(names):
        original, edited = before / name, after / name
        patch.writelines(difflib.unified_diff(
            original.read_text(encoding='utf-8').splitlines(keepends=True) if original.exists() else [],
            edited.read_text(encoding='utf-8').splitlines(keepends=True) if edited.exists() else [],
            fromfile=f'a/{name.as_posix()}' if original.exists() else '/dev/null',
            tofile=f'b/{name.as_posix()}' if edited.exists() else '/dev/null'))
