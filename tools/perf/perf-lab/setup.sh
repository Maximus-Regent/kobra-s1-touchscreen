#!/usr/bin/env bash
# Build the design renderer with software draw work on the calling thread.
set -euo pipefail
source_host=${PERF_LAB_DESIGN_HOST:-$HOME/design-host}
target=${PERF_LAB_HOST:-$HOME/.cache/kobra-perf-lab}
test -d "$source_host/lvgl/src" && test -f "$source_host/build/lv_conf.h" || {
    echo 'Build scratch/design/host first. See its README.md.' >&2
    exit 1
}
compiler=${PERF_LAB_CLANG:-clang-18}
jobs=${PERF_LAB_BUILD_JOBS:-8}
mkdir -p "$target"
exec 9>"$target/build.lock"
flock 9
work=$(mktemp -d "$target/.build.XXXXXX")
trap 'rm -r -- "$work"' EXIT

mkdir -p "$work/obj" "$work/pylv/lvgl"
sed -E 's/^(#define LV_USE_OS +).*/\1LV_OS_NONE/' \
    "$source_host/build/lv_conf.h" > "$work/lv_conf.h"
grep -q '^#define LV_USE_OS *LV_OS_NONE$' "$work/lv_conf.h"
find "$source_host/lvgl/src" -name '*.c' ! -path '*thorvg*' -print0 > "$work/sources"
export PERF_LAB_COMPILE_SRC="$source_host/lvgl" PERF_LAB_COMPILE_OUT="$work" PERF_LAB_COMPILE_CC="$compiler"
xargs -0 -P "$jobs" -I '{}' bash -c '
    relative=${1#"$PERF_LAB_COMPILE_SRC/"}
    object=${relative//\//_}.o
    "$PERF_LAB_COMPILE_CC" -O2 -fPIC -w -Wno-implicit-function-declaration \
        -DLV_CONF_INCLUDE_SIMPLE -I "$PERF_LAB_COMPILE_OUT" -I "$PERF_LAB_COMPILE_SRC" \
        -c "$1" -o "$PERF_LAB_COMPILE_OUT/obj/$object"
' perf-lab-compile '{}' < "$work/sources"
"$compiler" -shared -o "$work/liblvgl-perf-lab.so" "$work"/obj/*.o -lm -lpthread
cp "$source_host/pylv/lvgl/__init__.py" "$work/pylv/lvgl/"
mkdir -p "$target/pylv/lvgl"
mv -f "$work/liblvgl-perf-lab.so" "$target/"
mv -f "$work/lv_conf.h" "$target/"
mv -f "$work/pylv/lvgl/__init__.py" "$target/pylv/lvgl/"
ln -sfn ../../liblvgl-perf-lab.so "$target/pylv/lvgl/lvgl-arm-linux-uclibc.so"
if [[ -f $source_host/NotoSansHans-Medium.otf ]]; then
    ln -sfn "$source_host/NotoSansHans-Medium.otf" "$target/NotoSansHans-Medium.otf"
fi
printf 'Synchronous LVGL built at %s\n' "$target/liblvgl-perf-lab.so"
