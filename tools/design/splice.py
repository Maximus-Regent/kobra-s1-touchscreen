# usage: splice.py NEWFILE START_MARKER END_MARKER  -> replace [START, END) in app/main.py with NEWFILE
import sys
p = '/home/z/kobra/scratch/design/app/main.py'
src = open(p).read()
new, start, end = open(sys.argv[1]).read(), sys.argv[2], sys.argv[3]
a = src.index(start)
b = src.index(end, a + 1)
open(p, 'w').write(src[:a] + new.rstrip('\n') + '\n\n' + src[b:])
print('spliced', start.strip(), '->', end.strip())
