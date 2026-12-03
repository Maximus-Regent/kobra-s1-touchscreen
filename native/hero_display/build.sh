#!/usr/bin/env bash
# Build app/libhero_display.so: composites the live status face onto the printer's screen in the Home hero
# (per-frame A8 gain + uv homography). Also builds a host copy under native/hero_display/build/ for tests.
# Needs cc, clang + lld and a uClibc ARM sysroot matching the printer (Rinkhals).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
build=$here/build
sysroot=${SYSROOT:-${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot}
mkdir -p "$build" "$out"
cc -O3 -Wall -Wextra -Werror -shared -fPIC "$here/hero_display.c" -o "$build/libhero_display.so"
clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -Wall -Wextra -Werror \
    -fPIC -c "$here/hero_display.c" -o "$build/hero-display-arm.o"
ld.lld-18 -shared --hash-style=both --no-undefined -o "$out/libhero_display.so" "$build/hero-display-arm.o"
file "$out/libhero_display.so" 2>/dev/null || true
