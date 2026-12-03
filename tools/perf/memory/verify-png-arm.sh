#!/usr/bin/env bash
# Recompile one decoder and link it against the existing tuned ARM object set.
set -euo pipefail
cd -- "$(dirname -- "$0")"
orig=/home/z/lvglbuild-work
sysroot=$orig/sysroot
work=$(mktemp -d /home/z/memory-png-arm.XXXXXX)
trap 'rm -r -- "$work"' EXIT
mkdir "$work/lvgl"
git -C "$orig/lvgl-src" archive b9fafb836e1645d5936d48f34be0991d68c40d03 | tar -xf - -C "$work/lvgl"
patch -s -p1 -d "$work/lvgl" < PATCH-LVGL-PNG.diff
clang-18 -target armv7a-unknown-linux-gnueabihf "--sysroot=$sysroot" -mcpu=cortex-a7 \
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -fPIC -fno-strict-aliasing -fno-short-enums \
    -nostdlibinc -isystem "$sysroot/usr/include" -I "$orig/tuned" -I "$work/lvgl" \
    -DLV_CONF_INCLUDE_SIMPLE -std=gnu99 -Wno-implicit-function-declaration \
    -c "$work/lvgl/src/libs/lodepng/lv_lodepng.c" -o "$work/lv_lodepng.o"
mapfile -d '' objects < <(find "$orig/tuned/obj" -name '*.o' ! -path '*/lodepng/lv_lodepng.o' -print0 | sort -z)
ld.lld-18 -shared -z defs -z noexecstack --hash-style=both -o "$work/liblvgl-fixed.so" \
    "${objects[@]}" "$work/lv_lodepng.o" -L "$sysroot/lib" -L "$sysroot/usr/lib" \
    -l:libstdc++.so.6 -l:libgcc_s.so.1 -l:libc.so.0 -rpath-link "$sysroot/lib"
readelf -h "$work/liblvgl-fixed.so" | awk '/Class:|Machine:|Flags:/'
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../lvglbuild python3 - \
    "$orig/tuned/lvgl-arm-linux-uclibc.so" "$work/liblvgl-fixed.so" <<'PY'
from pathlib import Path
import sys
from verify_abi import exports

before, after = (exports(Path(name)) for name in sys.argv[1:])
assert before and before == after
print(f'{len(after)} LVGL and ThorVG exports match the tuned ARM build.')
PY
