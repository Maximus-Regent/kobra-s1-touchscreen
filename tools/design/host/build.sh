#!/bin/bash
# Host (x86-64) build of the printer's exact LVGL (Rinkhals fork b9fafb8, the port's lv_conf.h) so the app can be
# rendered headlessly in WSL. Only change vs the printer: vector graphics/ThorVG off (the app draws no vectors).
set -euo pipefail
W=/home/z/design-host
SRC=/home/z/lvglbuild-work/lvgl-src
mkdir -p $W/obj $W/build
if [ ! -d $W/lvgl/src ]; then
  mkdir -p $W/lvgl
  git -C $SRC rev-parse HEAD > $W/lvgl/COMMIT
  cp -r $SRC/src $SRC/*.h $W/lvgl/
fi
sed -e 's/^#define LV_USE_VECTOR_GRAPHIC .*/#define LV_USE_VECTOR_GRAPHIC 0/' \
    -e 's/^#define LV_USE_THORVG_INTERNAL .*/#define LV_USE_THORVG_INTERNAL 0/' \
    -e 's/^#define LV_USE_LOTTIE .*/#define LV_USE_LOTTIE 0/' \
    /home/z/lvglbuild-work/scalar-stock-conf.h > $W/build/lv_conf.h
grep -n "LV_USE_VECTOR_GRAPHIC \|LV_USE_THORVG_INTERNAL " $W/build/lv_conf.h
cd $W
find lvgl/src -name '*.c' ! -path '*thorvg*' > obj/list.txt
wc -l < obj/list.txt
xargs -P "$(nproc)" -I{} sh -c 'o=obj/$(echo {} | tr / _).o; [ -f $o ] || clang-18 -O2 -fPIC -w -Wno-implicit-function-declaration -DLV_CONF_INCLUDE_SIMPLE -I build -I lvgl -c {} -o $o' < obj/list.txt
clang-18 -shared -o liblvgl-host.so obj/*.o -lpthread -lm
ls -la liblvgl-host.so
