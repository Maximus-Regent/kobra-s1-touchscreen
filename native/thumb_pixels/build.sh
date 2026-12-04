#!/usr/bin/env bash
# Build the scalar host fixture and the Cortex-A7 thumbnail helper.
set -euo pipefail
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --host-only ) ]]; then
    echo "Usage: $0 [--host-only]" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
build=$here/build
sysroot=${SYSROOT:-${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot}
flags=(-O3 -Wall -Wextra -Werror -fPIC -fvisibility=hidden -ffp-contract=off)
mkdir -p "$build"
cc "${flags[@]}" -shared "$here/thumb_pixels.c" -o "$build/libthumb_pixels.so"
if [[ ${1:-} == --host-only ]]; then
    exit 0
fi
clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard "${flags[@]}" \
    -c "$here/thumb_pixels.c" -o "$build/thumb_pixels.o"
ld.lld-18 -shared --hash-style=both --no-undefined --as-needed -L "$sysroot/lib" \
    "$build/thumb_pixels.o" -l:libc.so.0 -o "$out/libthumb_pixels.so"
