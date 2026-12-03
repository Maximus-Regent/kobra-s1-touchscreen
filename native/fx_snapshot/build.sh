#!/usr/bin/env bash
# Build app/fx_snapshot.so: lv_snapshot_take_to_draw_buf for the stock Rinkhals LVGL, which doesn't export it.
# Without this companion the app falls back to normal rail navigation (no cached slides, fades or repair).
# Compiles the upstream LVGL snapshot implementation (lv_snapshot.c, MIT, see LVGL-LICENCE.txt) against the stock
# LVGL ABI. Needs clang 18 + LLD 18, the Cortex-A7 uClibc sysroot, the LVGL source at the pinned commit, the
# lv_port_linux checkout for lv_conf.h, and the stock ARM LVGL library for the import check.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app}
lvwork=${LVGL_WORK:-$HOME/lvglbuild-work}
sysroot=${SYSROOT:-$lvwork/sysroot}
stock=${LVGL_STOCK:-$lvwork/stock/lvgl-arm-linux-uclibc.so}
work=$(mktemp -d "${TMPDIR:-/tmp}/kobra-fx-snapshot.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
[[ $(git -C "$lvwork/lvgl-src" rev-parse HEAD) == b9fafb836e1645d5936d48f34be0991d68c40d03 ]]
cmp "$here/lv_snapshot.c" "$lvwork/lvgl-src/src/others/snapshot/lv_snapshot.c"
mkdir "$work/.build"
git -C "$lvwork/lv_port_linux" show 82904b3c672ac03ea7e03e34d05ee174b3052307:lv_conf.h > "$work/.build/lv_conf.h"
cp "$here/snapshot.c" "$work/.build/"
cd "$work"
"${LVGL_CC:-clang-18}" -target armv7a-unknown-linux-gnueabihf --sysroot="$sysroot" -mcpu=cortex-a7 \
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -fPIC -nostdlibinc -isystem "$sysroot/usr/include" \
    -I "$lvwork/lvgl-src" -I .build -DLV_CONF_INCLUDE_SIMPLE -ffunction-sections -fdata-sections \
    -c .build/snapshot.c -o .build/snapshot.o
"${LVGL_LD:-ld.lld-18}" -shared -z noexecstack --hash-style=both -o fx_snapshot.so .build/snapshot.o
sha256sum -c <<< 'b0cab191175b3bdb39dfaafbcb27fb680cf95830a22f84d0b856883d3922a76d  fx_snapshot.so'
exports=$(arm-linux-gnueabihf-nm -D --defined-only "$stock" | awk '{print $3}')
while read -r symbol; do
    grep -Fxq "$symbol" <<< "$exports"
done < <(arm-linux-gnueabihf-nm -D --undefined-only fx_snapshot.so | awk '{print $NF}')
mkdir -p "$out"
cp fx_snapshot.so "$out/fx_snapshot.so"
