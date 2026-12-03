#!/usr/bin/env bash
# Build the x86-64 test library and the Rinkhals ARM hero codec.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
build=$here/build
sysroot=${SYSROOT:-${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot}
lz4=$(bash "$here/fetch-lz4.sh")
flags=(-O3 -Wall -Wextra -Werror -fPIC -fvisibility=hidden -DLZ4LIB_VISIBILITY= -DLZ4LIB_VISIBILITY_STATIC= -ffunction-sections)
cc "${flags[@]}" -shared -Wl,--gc-sections -I "$lz4" "$here/hero_codec.c" "$lz4/lz4.c" "$lz4/lz4hc.c" -o "$build/libhero_codec.so"
for file in "$here/hero_codec.c" "$lz4/lz4.c" "$lz4/lz4hc.c"; do
    clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot"         -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard "${flags[@]}" -I "$lz4"         -c "$file" -o "$build/$(basename "$file").o"
done
ld.lld-18 -shared --hash-style=both --gc-sections --no-undefined -L "$sysroot/lib"     "$build/hero_codec.c.o" "$build/lz4.c.o" "$build/lz4hc.c.o" -l:libc.so.0 -o "$out/libhero_codec.so"
