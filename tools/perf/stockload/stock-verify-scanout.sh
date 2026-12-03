#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/stockload
name=${1:-deployed-after-scanout}
[[ "$name" =~ ^[a-z0-9-]+$ ]]
python3 - <<'PY' | ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'python -' >"results/$name.raw"
from pathlib import Path

source = Path('/home/z/kobra/scratch/review/pipeline/rp.py').read_text()
body, end = source.rsplit('\nmain()', 1)
assert not end.strip()
print(body)
print('display = Drm(); sys.stdout.buffer.write(display._map(display.current())[:1536000])')
PY
python3 - "$name" <<'PY'
from pathlib import Path
from PIL import Image, ImageOps
import sys

root = Path('results')
data = (root / (sys.argv[1] + '.raw')).read_bytes()
assert len(data) == 1536000
image = Image.frombytes('RGB', (800, 480), data, 'raw', 'BGRX')
ImageOps.flip(ImageOps.mirror(image)).save(root / (sys.argv[1] + '.png'))
PY
