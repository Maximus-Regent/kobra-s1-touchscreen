#!/usr/bin/env bash
# Build app/artifacts/snapshot_repair.so: clipped LVGL redraw of stale slide destinations, rotated into the
# retained CMA snapshot page. Needs clang + lld, a uClibc ARM sysroot matching the printer (Rinkhals), the
# pinned LVGL source and the stock lv_conf.h. Every undefined symbol is checked against the stock LVGL library.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app/artifacts}
work=${LVGL_WORK:-$HOME/lvglbuild-work}
src=${LVGL_SOURCE:-$work/lvgl-src}
config=${LVGL_CONFIG:?Set LVGL_CONFIG to the directory containing the pinned stock lv_conf.h}
stock=${LVGL_STOCK:-$work/stock/lvgl-arm-linux-uclibc.so}
sysroot=${SYSROOT:-$work/sysroot}
compiler=${LVGL_CC:-clang-18}
linker=${LVGL_LD:-ld.lld-18}
mkdir -p "$out"
obj=$(mktemp "$out/.snapshot-repair.XXXXXX")
trap 'rm -f -- "$obj"' EXIT
"$compiler" --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 \
    -Wall -Wextra -Werror -fPIC -I "$src" -I "$config" -DLV_CONF_INCLUDE_SIMPLE \
    -c "$here/snapshot_repair.c" -o "$obj"
"$linker" -shared -z noexecstack --hash-style=both -o "$out/snapshot_repair.so" "$obj"
while read -r symbol; do
    arm-linux-gnueabihf-nm -D --defined-only "$stock" | awk '{print $NF}' | grep -Fx "$symbol" >/dev/null
done < <(arm-linux-gnueabihf-nm -D --undefined-only "$out/snapshot_repair.so" | awk '{print $NF}')
arm-linux-gnueabihf-readelf -h "$out/snapshot_repair.so" | grep -E 'Class:|Machine:|Flags:'
