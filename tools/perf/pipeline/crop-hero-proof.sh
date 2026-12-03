#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/pipeline
mkdir -p results/design3d
python3 - <<'PY'
from PIL import Image

with Image.open('../../design3d/perf/formats/design3d-xrgb8888-zlib-f000.png') as capture:
    assert capture.size == (800, 480)
    capture.crop((104, 52, 424, 480)).save('results/design3d/hero-320x428.png')
PY
