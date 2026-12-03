#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
find /home/z/lvglbuild-work -name lv_snapshot.h -o -name lv_linux_fbdev.c -o -name lv_evdev.c -o -name '*uclibc.so'
root=/home/z/lvglbuild-work
find "$root/sysroot" -name '*crt*.o' -o -name 'libpthread*' -o -name 'librt*'
for library in "$root"/{stock,tuned}/lvgl-arm-linux-uclibc.so; do
    arm-linux-gnueabihf-nm -D "$library" | grep -E 'lv_snapshot_|lv_draw_buf_init|lv_evdev_'
done
sed -n '25,180p' "$root/lvgl-src/src/others/snapshot/lv_snapshot.c"
grep -nE 'while|EV_SYN|continue_reading|break' "$root/lvgl-src/src/drivers/evdev/lv_evdev.c"
