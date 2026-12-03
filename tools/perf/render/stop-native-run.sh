#!/usr/bin/env bash
# Ask an owned shared-benchmark runner to restore the panel immediately.
set -euo pipefail
session=${1:?session required}
[[ $session =~ ^[a-zA-Z0-9_-]+$ ]]
ssh -o BatchMode=yes -o ConnectTimeout=8 kobra "python - '$session'" <<'PY'
import os
import signal
import sys
from pathlib import Path

session = sys.argv[1]
runtime = Path('/tmp/render', 'bench-' + session)
job = Path('/useremain/tmp/render', runtime.name)
owner = (job / 'owner').read_text().strip()
assert owner.startswith('render ') and owner == Path('/tmp/panel.lock/owner').read_text().strip()
matches = {}
for proc in Path('/proc').iterdir():
    if not proc.name.isdecimal():
        continue
    try:
        argv = (proc / 'cmdline').read_bytes().split(b'\0')
        if argv[:3] == [b'sh', b'tools/panel-run.sh', os.fsencode(job)] and (proc / 'cwd').readlink() == runtime:
            status = (proc / 'stat').read_text().rsplit(') ', 1)[1].split()
            matches[int(proc.name)] = int(status[1])
    except (FileNotFoundError, ProcessLookupError):
        continue
roots = [pid for pid, parent in matches.items() if parent not in matches]
assert len(roots) == 1, roots
os.kill(roots[0], signal.SIGTERM)
print('Requested restoration from the owned benchmark runner:', roots[0])
PY
