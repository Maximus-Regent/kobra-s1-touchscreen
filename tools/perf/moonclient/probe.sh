#!/bin/bash
set -eu
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra python - <<'PY'
import importlib.util
import os
import sys
print(sys.version.split()[0])
for m in ('json', '_json', 'socket', 'ssl', 'select', 'websocket', 'websockets', 'wsproto', 'tornado'):
    s = importlib.util.find_spec(m)
    print(m, s.origin if s else 'absent')
PY
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'ps | sed -n "/K3SysUi\|moonraker.py\|python main.py/p"; grep MemAvailable /proc/meminfo; cat /tmp/panel.lock/owner 2>/dev/null || :'
