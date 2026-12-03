#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${LVGL_WORK:-$HOME/lvglbuild-work}
fx=../fx60-neon
mkdir -p build/host
flags=(--target=arm-linux-uclibcgnueabihf "--sysroot=$work/sysroot"
       -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -O3 -Wall -Wextra -Werror -fPIC)
clang-18 "${flags[@]}" -I "$fx" -c app/instant_fx.c -o build/instant_fx.o
clang-18 "${flags[@]}" -c "$fx/fx60.c" -o build/fx60.o
ld.lld-18 -shared --hash-style=both --no-undefined -o build/libinstant_fx.so \
    build/instant_fx.o build/fx60.o "$work/sysroot/lib/libc.so.0" "$work/sysroot/lib/libgcc_s.so.1"
cp ../fx60-rga/artifacts/fx_snapshot.so build/

src="$work/lvgl-src"
git -C "$work/lv_port_linux" show 82904b3c672ac03ea7e03e34d05ee174b3052307:lv_conf.h >build/lv_conf.h
cat >build/snapshot.c <<'EOF'
#include "src/lv_conf_internal.h"
#undef LV_USE_SNAPSHOT
#define LV_USE_SNAPSHOT 1
#include "src/others/snapshot/lv_snapshot.c"
EOF
clang-18 -shared -fPIC -O2 -DLV_CONF_INCLUDE_SIMPLE -I "$src" -I build \
    build/snapshot.c -o build/host/fx_snapshot.so
clang-18 -shared -fPIC -O2 -I "$fx" app/instant_fx.c "$fx/fx60.c" -o build/host/libinstant_fx.so
