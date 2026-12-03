#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
sysroot=${LVGL_WORK:-/home/z/lvglbuild-work}/sysroot
mkdir -p .build artifacts
cc=${LVGL_CC:-clang++-18}
ld=${LVGL_LD:-ld.lld-18}
include="$sysroot/usr/include"
cxx="$include/c++/11.4.0"
"$cc" -target armv7a-unknown-linux-gnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm \
    -O3 -fPIC -fvisibility=hidden -std=gnu++17 -Wall -Wextra -Werror -nostdlibinc -nostdinc++ \
    -isystem "$cxx" -isystem "$cxx/arm-buildroot-linux-uclibcgnueabihf" -isystem "$cxx/backward" \
    -isystem "$include" -isystem .reference/include -isystem .reference \
    -c fb_rga.cpp -o .build/fb_rga.o
"$ld" -shared -z defs -z noexecstack --hash-style=both --exclude-libs ALL \
    -o artifacts/fb_rga.so .build/fb_rga.o .reference/librga.a \
    -L "$sysroot/lib" -L "$sysroot/usr/lib" -rpath-link "$sysroot/lib" \
    -l:libstdc++.so.6 -l:libgcc_s.so.1 -l:libc.so.0 -l:ld-uClibc.so.1
arm-linux-gnueabihf-strip --strip-unneeded artifacts/fb_rga.so
cp .reference/librga-LICENSE artifacts/librga-LICENSE
arm-linux-gnueabihf-readelf -d artifacts/fb_rga.so | grep NEEDED
