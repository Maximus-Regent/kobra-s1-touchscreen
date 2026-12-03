#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:-.build/neon-control}
case "$out" in .build/*) ;; *) exit 2 ;; esac
mkdir -p "$out"
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
flags=(--target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" -mcpu=cortex-a7
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -Wall -Wextra -Werror)
clang-18 "${flags[@]}" -ffunction-sections -fdata-sections -fPIC -I ../fx60-neon \
    -c neon_control.c -o "$out/control.o"
clang-18 "${flags[@]}" -ffunction-sections -fdata-sections -fPIC \
    -c ../fx60-neon/fx60.c -o "$out/rows.o"
printf '{ global: neon_compose; local: *; };\n' >"$out/neon.exports"
ld.lld-18 -shared --gc-sections -z defs -z noexecstack --hash-style=both \
    --version-script="$out/neon.exports" -o "$out/neon_control.so" \
    "$out/control.o" "$out/rows.o" -L "$sysroot/lib" -l:libc.so.0

clang-18 "${flags[@]}" -c neon-loader-smoke.c -o "$out/smoke.o"
clang-18 "${flags[@]}" -c neon-loader-start.S -o "$out/start.o"
ld.lld-18 -z defs -z noexecstack --hash-style=both --dynamic-linker /lib/ld-uClibc.so.1 \
    -o "$out/loader-smoke" "$out/start.o" "$out/smoke.o" -L "$sysroot/lib" \
    -l:libc.so.0 -l:ld-uClibc.so.1
readelf -d -l "$out/neon_control.so"
readelf -d -l "$out/loader-smoke"
needed=$(readelf -d "$out/neon_control.so" | sed -n 's/.*Shared library: \[\(.*\)\].*/\1/p')
[[ $needed == libc.so.0 && -e $sysroot/lib/libc.so.0 && -e $sysroot/lib/ld-uClibc.so.1 ]]
emulator=$(command -v qemu-arm-static || command -v qemu-arm)
"$emulator" -cpu cortex-a7 -L "$sysroot" "$out/loader-smoke" "$(realpath "$out/neon_control.so")"
