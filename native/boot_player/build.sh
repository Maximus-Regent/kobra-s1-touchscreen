#!/bin/sh
# Build app/boot-player: the static native player that draws the boot / Wi-Fi-wait screen
# (hero turntable + status plate) straight to the framebuffer before Python starts.
# Layout constants come from app/hero_layout.py so boot and Home line up pixel-for-pixel.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
cd "$here"
PYTHONPATH="$here/../../app" python3 - <<'PYLAYOUT'
from pathlib import Path
from hero_layout import BOOT_FRAME_PERIOD, HOME_HERO_RECT
names = ('HERO_X', 'HERO_Y', 'HERO_WIDTH', 'HERO_HEIGHT')
defines = ''.join(f'#define {name} {value}\n' for name, value in zip(names, HOME_HERO_RECT))
defines += f'#define BOOT_FRAME_NS {round(BOOT_FRAME_PERIOD * 1e9)}\n'
Path('boot-layout.h').write_text(defines, encoding='ascii')
PYLAYOUT
compiler=${CC:-arm-linux-gnueabihf-gcc}
"$compiler" -std=c11 -O3 -Wall -Wextra -Werror -static -s -mcpu=cortex-a7 \
    -mfpu=neon-vfpv4 -mfloat-abi=hard boot-player.c -o "$out/boot-player"
file "$out/boot-player" 2>/dev/null || true
