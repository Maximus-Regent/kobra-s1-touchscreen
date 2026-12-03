#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
for name in qemu-arm-static qemu-arm clang-18 ld.lld-18 arm-linux-gnueabihf-gcc arm-linux-gnueabihf-readelf; do
    command -v "$name" || true
done
find /home/z/lvglbuild-work/sysroot -maxdepth 3 \( -name 'ld-uClibc*' -o -name 'libc.so.0' -o -name 'libuClibc*' \) -ls
dpkg -l qemu-user qemu-user-static 2>/dev/null || true
for name in libc.so.0 ld-uClibc.so.1; do
    arm-linux-gnueabihf-nm -D "/home/z/lvglbuild-work/sysroot/lib/$name" | grep -E ' (__uClibc_main|dlopen|dlsym|dlclose|dlerror)$' || true
done
