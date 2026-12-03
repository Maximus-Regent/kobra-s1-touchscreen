#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
mkdir -p build
clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard \
    -O3 -Wall -Wextra -Werror -fPIC -c fx60.c -o build/fx60.o
ld.lld-18 -shared --hash-style=both --no-undefined -soname libfx60.so \
    -o build/libfx60.so build/fx60.o "$sysroot/lib/libc.so.0" "$sysroot/lib/libgcc_s.so.1"
readelf -d build/libfx60.so
