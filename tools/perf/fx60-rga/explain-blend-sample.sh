#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 - <<'PY'
from pathlib import Path
x, y = 423, 15
pixel = (y * 800 + x) * 4
root = Path('.build/retest-clean-boot')
for name in ('scene-a-rotated.raw', 'scene-b-rotated.raw'):
    bgra = root.joinpath(name).read_bytes()[pixel:pixel + 4]
    print(name, list(bgra))
PY
