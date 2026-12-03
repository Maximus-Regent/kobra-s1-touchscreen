#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out=checks/display
mkdir -p "$out"
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
cc -O3 -Wall -Wextra -Werror -shared -fPIC hero_display.c -o "$out/libhero_display.so"
clang-18 --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -Wall -Wextra -Werror \
    -fPIC -c hero_display.c -o "$out/hero-display-arm.o"
ld.lld-18 -shared --hash-style=both --no-undefined -o libhero_display.so "$out/hero-display-arm.o"

if [[ ${1:-} == --bench || ${1:-} == --real-bench ]]; then
    zlib_arm=checks/tint-native/zlib-arm
    cc -O3 -Wall -Wextra -Werror bench-display.c hero_display.c -lz -o "$out/bench-host"
    arm-linux-gnueabihf-gcc -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -Wall -Wextra -Werror \
        -static -I "$zlib_arm" bench-display.c hero_display.c "$zlib_arm/libz.a" -o "$out/bench-arm"
    if [[ $1 == --real-bench ]]; then
        "$out/bench-host" --real "$2" | tee "$3/bench-host.json"
        qemu-arm -cpu cortex-a7 "$out/bench-arm" --real "$2" | tee "$3/bench-arm.json"
    else
        "$out/bench-host" | tee "$out/bench-host.json"
        qemu-arm -cpu cortex-a7 "$out/bench-arm" | tee "$out/bench-arm.json"
        "$out/bench-host" 56 | tee "$out/bench-host-visible.json"
        qemu-arm -cpu cortex-a7 "$out/bench-arm" 56 | tee "$out/bench-arm-visible.json"
    fi
fi
