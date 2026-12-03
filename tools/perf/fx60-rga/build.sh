#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
lvwork=${LVGL_WORK:-/home/z/lvglbuild-work}
rgawork=${RGA_TRACK:-../rga}
sysroot=$lvwork/sysroot
include=$sysroot/usr/include
cxx=$include/c++/11.4.0
cc=${LVGL_CC:-clang-18}
ld=${LVGL_LD:-ld.lld-18}
mkdir -p .build artifacts
flags=(-target armv7a-unknown-linux-gnueabihf --sysroot="$sysroot" -mcpu=cortex-a7
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -fPIC -nostdlibinc)
job_symbols=$(arm-linux-gnueabihf-nm -C --defined-only "$rgawork/.reference/librga.a")
job_flag=()
if [[ $job_symbols == *' T imbeginJob('* && $job_symbols == *' T improcessTask('* &&
      $job_symbols == *' T imendJob('* && $job_symbols == *' T imcancelJob('* ]]; then
    job_flag+=(-DFX_RGA_BATCH=1)
else
    echo 'The ARM librga archive omits the RGA task API; slide rectangles share one watchdog request.'
fi
"$cc" "${flags[@]}" -x c++ -std=gnu++17 -fvisibility=hidden -Wall -Wextra -Werror -nostdinc++ \
    -isystem "$cxx" -isystem "$cxx/arm-buildroot-linux-uclibcgnueabihf" -isystem "$cxx/backward" \
    -isystem "$include" -isystem "$rgawork/.reference/include" -isystem "$rgawork/.reference" -iquote "$rgawork" \
    "${job_flag[@]}" -c fx_rga.cpp -o .build/fx_rga.o
libs=(-L "$sysroot/lib" -L "$sysroot/usr/lib" -rpath-link "$sysroot/lib")
printf '{ global: fx_*; local: *; };\n' >.build/rga.exports
"$ld" -shared -z defs -z noexecstack --hash-style=both --exclude-libs ALL \
    --version-script=.build/rga.exports \
    -o artifacts/fx_rga.so .build/fx_rga.o "$rgawork/.reference/librga.a" "${libs[@]}" \
    -l:libstdc++.so.6 -l:libgcc_s.so.1 -l:libc.so.0 -l:ld-uClibc.so.1

# Installed LVGL omits the snapshot entry points. Compile the pinned upstream
# snapshot implementation against the same configuration and exported LVGL ABI.
test "$(git -C "$lvwork/lvgl-src" rev-parse HEAD)" = b9fafb836e1645d5936d48f34be0991d68c40d03
port_commit=82904b3c672ac03ea7e03e34d05ee174b3052307
git -C "$lvwork/lv_port_linux" show "$port_commit:lv_conf.h" >.build/lv_conf.h
cat >.build/snapshot.c <<'EOF'
#include "src/lv_conf_internal.h"
#undef LV_USE_SNAPSHOT
#define LV_USE_SNAPSHOT 1
#include "src/others/snapshot/lv_snapshot.c"
EOF
"$cc" "${flags[@]}" -isystem "$include" -I "$lvwork/lvgl-src" -I .build -DLV_CONF_INCLUDE_SIMPLE \
    -ffunction-sections -fdata-sections -c .build/snapshot.c -o .build/snapshot.o
"$ld" -shared -z noexecstack --hash-style=both -o artifacts/fx_snapshot.so .build/snapshot.o
while read -r symbol; do
    arm-linux-gnueabihf-nm -D "$lvwork/stock/lvgl-arm-linux-uclibc.so" | awk '{print $3}' | grep -Fx "$symbol" >/dev/null
done < <(arm-linux-gnueabihf-nm -D --undefined-only artifacts/fx_snapshot.so | awk '{print $NF}')
cp "$rgawork/.reference/librga-LICENSE" artifacts/librga-LICENSE
arm-linux-gnueabihf-readelf -d artifacts/fx_rga.so | grep NEEDED
