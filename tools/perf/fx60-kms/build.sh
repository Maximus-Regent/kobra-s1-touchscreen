#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
mkdir -p build
arm-linux-gnueabihf-gcc -O3 -Wall -Wextra -Werror -shared -fPIC -nostdlib -ffreestanding \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard \
    -Wl,-z,defs,--hash-style=both -o build/kms_pixels.so kms_pixels.c
cc -O2 -Wall -Wextra -Werror -shared -fPIC -o build/kms_pixels-host.so kms_pixels.c
file build/kms_pixels.so
if arm-linux-gnueabihf-readelf -d build/kms_pixels.so | grep NEEDED; then
    exit 1
fi
python3 - <<'PY'
from PIL import Image
from pathlib import Path

source = Path('../../design/after-proto')
for name, fn in [('home', 'r3-02-home.png'), ('filament', 'r3-19-filament.png')]:
    img = Image.open(source / fn).convert('RGB')
    assert img.size == (800, 480), img.size
    pixels = img.transpose(Image.Transpose.ROTATE_180).tobytes('raw', 'BGRX')
    Path('build', name + '.raw').write_bytes(pixels)
PY
