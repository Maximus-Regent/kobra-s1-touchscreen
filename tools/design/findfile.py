# Print "page index" of the first file whose short name contains argv[1], in the app's A-Z order (6 per page).
import sys, re, os
sys.path.insert(0, '/home/z/kobra/scratch/design/app')
names = [l.strip() for l in sys.stdin if l.strip() and (l.strip().endswith('.gcode') or l.strip().endswith('.3mf'))]
_TAIL = re.compile(r'(_plate\(\d+\))?(_[A-Za-z][A-Za-z0-9+\-]*)?_\d+(\.\d+)?(mm)?_(\d+d)?(\d+h)?(\d+m)?(\d+s)?$')
def short(n):
    for suf in ('.gcode.3mf', '.gcode', '.acm', '.3mf'):
        if n.lower().endswith(suf):
            n = n[:-len(suf)]
            break
    n = re.sub(r'^\d{4}-\d{4}-', '', n)
    n2 = _TAIL.sub('', n)
    n = n2 if n2.strip() else n
    return n.replace('_', ' ').strip()
s = sorted(names, key=lambda x: short(x).lower())
for i, n in enumerate(s):
    if sys.argv[1].lower() in n.lower():
        print(i // 6, i % 6, n)
        break
