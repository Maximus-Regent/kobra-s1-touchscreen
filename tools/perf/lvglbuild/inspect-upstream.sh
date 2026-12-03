#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${LVGL_WORK:-$HOME/lvglbuild-work}
commit=371b00fd14259b7d8e0ff2223fa4919111047fa6
lib=lvgl-arm-linux-uclibc.so
if [ ! -d "$work/rinkhals/.git" ]; then git init -q "$work/rinkhals"; fi
if ! git -C "$work/rinkhals" cat-file -e "$commit^{commit}" 2>/dev/null; then
    git -C "$work/rinkhals" fetch -q --depth 1 https://github.com/jbatonnet/Rinkhals.git "$commit"
fi
{
    git -C "$work/rinkhals" show -s --format='%H %cs %s' "$commit"
    git -C "$work/rinkhals" ls-tree -r --name-only "$commit" | grep -Ei 'lvgl|lv_port|toolchain'
    git -C "$work/rinkhals" grep -n -E 'lv_port_linux|armv7ve|vfpv4-d16' "$commit" -- .github tools scripts || true
    git -C "$work/lv_port_linux" ls-tree 82904b3c672ac03ea7e03e34d05ee174b3052307 lvgl
    git -C "$work/lvgl-src" show -s --format='%H %cs %s' HEAD
    grep -E 'LVGL_VERSION_(MAJOR|MINOR|PATCH|INFO)' "$work/lvgl-src/lv_version.h"
    git -C "$work/rinkhals" show "$commit:files/3-rinkhals/opt/rinkhals/ui/lvgl/$lib" | sha256sum
    git -C "$work/rinkhals" show "$commit:files/3-rinkhals/opt/rinkhals/ui/lvgl/__init__.py" | sha256sum
    readelf -W -S "$work/stock/$lib"
} | tee results/upstream.txt

{
    for symbol in lv_font_get_glyph_dsc_fmt_txt lv_font_get_bitmap_fmt_txt lv_thread_sync_init \
                  lv_thread_sync_wait lv_draw_sw_init lv_linux_fbdev_set_file lv_init lv_tiny_ttf_create_file; do
        arm-linux-gnueabihf-objdump -d "--disassemble=$symbol" "$work/stock/$lib"
    done
} > results/stock-layout-evidence.txt
