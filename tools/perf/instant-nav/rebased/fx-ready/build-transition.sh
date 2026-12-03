#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
compiler=${LVGL_CC:-clang-18}
linker=${LVGL_LD:-ld.lld-18}
mkdir -p artifacts
obj=$(mktemp artifacts/.ui-transition.XXXXXX)
trap 'rm -f -- "$obj"' EXIT
"$compiler" --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 \
    -Wall -Wextra -Werror -fPIC -c ui_transition_rows.c -o "$obj"
"$linker" -shared -z defs -z noexecstack --hash-style=both \
    -o artifacts/ui_transition.so "$obj" -L "$sysroot/lib" -l:libc.so.0
