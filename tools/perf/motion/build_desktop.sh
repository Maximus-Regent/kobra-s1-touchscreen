#!/usr/bin/env bash
# Build a host-only LVGL widget test library from the Rinkhals source already fetched by lvglbuild.
set -euo pipefail
cd "$(dirname "$0")"
work=$(pwd -P)/desktop
source=/home/z/lvglbuild-work/lvgl-src
binding=/home/z/lvglbuild-work/stock/__init__.py
test -f "$source/lvgl.h"
mkdir -p "$work/lvgl" "$work/objects" "$work/deps"
cp "$binding" "$work/lvgl/__init__.py"
if ! PYTHONPATH="$work/deps" python3 -c 'import cffi' >/dev/null 2>&1; then
    pip install --disable-pip-version-check --no-cache-dir --target "$work/deps" 'cffi==1.17.1'
fi
cat > "$work/lv_conf.h" <<'EOF'
#ifndef LV_CONF_H
#define LV_CONF_H
#define LV_USE_STDLIB_MALLOC LV_STDLIB_CLIB
#define LV_USE_STDLIB_STRING LV_STDLIB_CLIB
#define LV_USE_STDLIB_SPRINTF LV_STDLIB_CLIB
#define LV_USE_LOG 1
#endif
EOF
export MOTION_DESKTOP="$work" MOTION_LVGL_SRC="$source"
find "$source/src" -name '*.c' -print0 | xargs -0 -n 1 -P 8 bash -c '
    path=$1
    name=${path#"$MOTION_LVGL_SRC/src/"}
    object="$MOTION_DESKTOP/objects/${name//\//_}.o"
    gcc -O1 -fPIC -DLV_CONF_INCLUDE_SIMPLE -I"$MOTION_DESKTOP" -c "$path" -o "$object"
' _
gcc -shared "$work"/objects/*.o -lm -o "$work/lvgl/lvgl-arm-linux-uclibc.so"
PYTHONPATH="$work:$work/deps" python3 -c 'import lvgl; lvgl.init(); print("Native host LVGL initialized")'
