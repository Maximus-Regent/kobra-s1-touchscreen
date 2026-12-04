#!/usr/bin/env bash
# Build the host test library and, unless --host-only is set, the Rinkhals ARM codec.
set -euo pipefail
if [[ $# -gt 1 || ( $# -eq 1 && $1 != --host-only ) ]]; then
    echo "Usage: $0 [--host-only]" >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
build=$here/build
sysroot=${SYSROOT:-${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot}
lz4=$(bash "$here/fetch-lz4.sh")
flags=(-O3 -Wall -Wextra -Werror -fPIC -fvisibility=hidden -DLZ4LIB_VISIBILITY= -DLZ4LIB_VISIBILITY_STATIC= -ffunction-sections)
mkdir -p "$build"
host_link=$(mktemp -d "$build/.host-link.XXXXXX")
trap 'rm -f -- "$host_link/libhero_codec.so"; rmdir -- "$host_link"' EXIT
cc "${flags[@]}" -shared -Wl,--gc-sections -I "$lz4" "$here/hero_codec.c" "$lz4/lz4.c" -o "$host_link/libhero_codec.so"
mv -f -- "$host_link/libhero_codec.so" "$build/libhero_codec.so"
if [[ ${1:-} == --host-only ]]; then
    exit 0
fi
for file in "$here/hero_codec.c" "$lz4/lz4.c"; do
    clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot"         -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard "${flags[@]}" -I "$lz4"         -c "$file" -o "$build/$(basename "$file").o"
done
ld.lld-18 -shared --hash-style=both --gc-sections --no-undefined -L "$sysroot/lib"     "$build/hero_codec.c.o" "$build/lz4.c.o" -l:libc.so.0 -o "$out/libhero_codec.so"
