#!/bin/bash
# Track-scoped 'shot' command using the full framebuffer captured on flash.
set -euo pipefail
cd "$(dirname "$0")"
[[ ${1:-} == shot && ${2:-} =~ ^design3d-[a-z0-9-]+$ ]]
mkdir -p final
python3 - "${3:-widget-verified}/$2.bgra.z" "final/$2.png" <<'PY'
import sys
import zlib
from pathlib import Path

from PIL import Image

pixels = zlib.decompress(Path(sys.argv[1]).read_bytes())
panel = Image.frombytes('RGB', (800, 480), pixels, 'raw', 'BGRX')
panel.transpose(Image.Transpose.ROTATE_180).save(sys.argv[2])
print(Path(sys.argv[2]).resolve())
PY
