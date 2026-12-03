#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes kobra 'python -' <<'PY'
import os
from pathlib import Path

wanted = {'gkapi', 'gklib', 'rinkhals-web', 'lighttpd', 'socat', 'mjpg_streamer', 'gkcam'}
owners = {}
for proc in Path('/proc').glob('[0-9]*'):
    try:
        name = (proc / 'comm').read_text().strip()
        if name in wanted:
            for fd in (proc / 'fd').iterdir():
                dest = os.readlink(fd)
                if dest.startswith('socket:['):
                    owners[dest[8:-1]] = (name, proc.name)
    except OSError:
        continue
for line in Path('/proc/net/tcp').read_text().splitlines()[1:]:
    fields = line.split()
    if fields[3] == '0A' and fields[9] in owners:
        print(*owners[fields[9]], 'TCP', int(fields[1].split(':')[-1], 16))
PY
ssh -o BatchMode=yes kobra 'if grep -qx lan /useremain/dev/remote_ctrl_mode 2>/dev/null; then echo "Stock API mode: LAN"; else echo "Stock API mode: other"; fi'
