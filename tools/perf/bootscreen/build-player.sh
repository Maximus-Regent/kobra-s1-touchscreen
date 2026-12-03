#!/bin/sh
set -eu
cd "$(dirname "$0")"
python3 - <<'PYLAYOUT'
from pathlib import Path
from hero_layout import BOOT_FRAME_PERIOD, HOME_HERO_RECT
names = ('HERO_X', 'HERO_Y', 'HERO_WIDTH', 'HERO_HEIGHT')
defines = ''.join(f'#define {name} {value}\n' for name, value in zip(names, HOME_HERO_RECT))
defines += f'#define BOOT_FRAME_NS {round(BOOT_FRAME_PERIOD * 1e9)}\n'
Path('boot-layout.h').write_text(defines, encoding='ascii')
PYLAYOUT
compiler=${CC:-arm-linux-gnueabihf-gcc}
"$compiler" -std=c11 -O3 -Wall -Wextra -Werror -static -s -mcpu=cortex-a7 \
    -mfpu=neon-vfpv4 -mfloat-abi=hard boot-player.c -o boot-player
file boot-player
