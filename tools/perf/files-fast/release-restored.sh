#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'cd /useremain/tmp/files-fast && python -B -' <<'PY'
from pathlib import Path
import panel_state
import rp

owner = Path('/tmp/panel.lock/owner')
assert owner.read_text().strip() == 'BROKEN files-fast 1796257458'
pid = panel_state.normal(925)
available = int(next(line.split()[1] for line in Path('/proc/meminfo').read_text().splitlines()
                     if line.startswith('MemAvailable:')))
assert available > 60 * 1024
fb, allocator, active = rp.fbid()
assert fb and active == 'active=1', (fb, allocator, active)
print(f'Verified deployed PID {pid}, exclusive touch grab, active framebuffer {fb} ({allocator}), MemAvailable {available} KiB', flush=True)
assert owner.read_text().strip() == 'BROKEN files-fast 1796257458'
owner.unlink()
owner.parent.rmdir()
PY
