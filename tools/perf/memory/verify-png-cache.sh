#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
host=/home/z/design-host
work=$(mktemp -d /home/z/memory-png.XXXXXX)
trap 'rm -r -- "$work"' EXIT
cp -a "$host/lvgl" "$work/lvgl"
patch -s -p1 -d "$work/lvgl" < PATCH-LVGL-PNG.diff
patched=lvgl_src_libs_lodepng_lv_lodepng.c.o
clang-18 -O2 -fPIC -w -Wno-implicit-function-declaration -DLV_CONF_INCLUDE_SIMPLE \
    -I "$host/build" -I "$work/lvgl" -c "$work/lvgl/src/libs/lodepng/lv_lodepng.c" -o "$work/$patched"
objects=()
for obj in "$host"/obj/*.o; do
    [[ ${obj##*/} = "$patched" ]] || objects+=("$obj")
done
clang-18 -shared -o "$work/liblvgl-fixed.so" \
    "${objects[@]}" "$work/$patched" -lpthread -lm
for library in "$host/liblvgl-host.so" "$work/liblvgl-fixed.so"; do
    label=${library##*/}
    clang-18 -DLV_CONF_INCLUDE_SIMPLE -I "$host/build" -I "$work/lvgl" \
        check-png-cache.c "$library" -o "$work/${label%.so}"
done
for label in liblvgl-host liblvgl-fixed liblvgl-fixed liblvgl-host; do
    echo "Library $label"
    expected=uncached
    [[ $label != liblvgl-host ]] || expected=reject
    "$work/$label" "$host/r4/gcodes/plinth.png" "$expected"
    "$work/$label" "$host/r4/gcodes/plinth.png" cached
done
