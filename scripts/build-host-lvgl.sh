#!/usr/bin/env bash
# Build the host-only Rinkhals LVGL binding for package and app checks.
set -euo pipefail
binding_dir=${1:?Usage: bash scripts/build-host-lvgl.sh BINDING_DIR}
build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

git init -q "$build_dir/lvgl"
git -C "$build_dir/lvgl" fetch -q --depth 1 https://github.com/jbatonnet/lvgl.git b9fafb836e1645d5936d48f34be0991d68c40d03
git -C "$build_dir/lvgl" checkout -q --detach FETCH_HEAD
curl -fsSL 'https://raw.githubusercontent.com/jbatonnet/lv_port_linux/82904b3c672ac03ea7e03e34d05ee174b3052307/lv_conf.h' \
    -o "$build_dir/lv_conf.upstream.h"
printf '%s  %s\n' c20b56c379eb91833da9f30a0299b7d4d1d7690d40e2bc44f98b93c96251132d \
    "$build_dir/lv_conf.upstream.h" | sha256sum -c -
sed -E 's/(#define LV_USE_(VECTOR_GRAPHIC|THORVG_INTERNAL|LOTTIE))[[:blank:]].*/\1 0/' \
    "$build_dir/lv_conf.upstream.h" > "$build_dir/lv_conf.h"
mkdir -p "$build_dir/binding" "$build_dir/obj"
curl -fsSL 'https://raw.githubusercontent.com/rinkhals-community/Rinkhals/87f44d6bb41741d30eda49f2b8654dea82c4e7ca/files/3-rinkhals/opt/rinkhals/ui/lvgl/__init__.py' \
    -o "$build_dir/binding/__init__.py"
printf '%s  %s\n' 158aa37f65566a85805392d0732a4aace7763605f38aba1413a9b158214dc2a8 \
    "$build_dir/binding/__init__.py" | sha256sum -c -

(
    cd "$build_dir"
    find lvgl/src -name '*.c' ! -path '*/thorvg/*' -print0 |
        nice -n 19 xargs -0 -P 2 -n 1 sh -ec '
            obj=$(printf "%s" "$1" | tr / _)
            clang-18 -O2 -fPIC -Wno-implicit-function-declaration -DLV_CONF_INCLUDE_SIMPLE \
                -I . -I lvgl -c "$1" -o "obj/$obj.o"
        ' sh
    clang-18 -shared -o binding/lvgl-arm-linux-uclibc.so obj/*.o -lpthread -lm
)
mkdir -p "$binding_dir"
mv -T "$build_dir/binding" "$binding_dir/lvgl"
