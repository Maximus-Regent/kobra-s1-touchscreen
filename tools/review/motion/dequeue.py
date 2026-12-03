import fcntl, os
from pathlib import Path
Q = Path('/tmp/panel.next')
fd = os.open('/tmp', os.O_RDONLY | os.O_DIRECTORY)
fcntl.flock(fd, fcntl.LOCK_EX)
lines = Q.read_text().splitlines(keepends=True) if Q.exists() else []
keep = [l for l in lines if l.split()[:1] != ['review-motion']]
if len(keep) != len(lines):
    with Q.open('r+') as q:
        q.write(''.join(keep)); q.truncate()
print('removed', len(lines) - len(keep)); print(''.join(keep))
os.close(fd)
