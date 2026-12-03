#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"

lvgl_commit=b9fafb836e1645d5936d48f34be0991d68c40d03
port_commit=82904b3c672ac03ea7e03e34d05ee174b3052307
stock_binding_digest=158aa37f65566a85805392d0732a4aace7763605f38aba1413a9b158214dc2a8
work=${LVGL_WORK:-$HOME/lvglbuild-work}
export LVGL_WORK="$work" LVGL_CC=${LVGL_CC:-clang-18} LVGL_LD=${LVGL_LD:-ld.lld-18}

mode=${1:-tuned}
case "$mode" in
    tuned|scalar) ;;
    *) printf 'Usage: %s [tuned|scalar]\n' "$0" >&2; exit 2 ;;
esac
mkdir -p "$work" artifacts
exec 9>"$work/build.lock"
flock 9

fetch() {
    local repo=$1 path=$2 commit=$3
    if [ ! -d "$path/.git" ]; then
        git init -q "$path"
    fi
    if ! git -C "$path" cat-file -e "$commit^{commit}" 2>/dev/null; then
        git -C "$path" fetch -q --depth 1 "https://github.com/jbatonnet/$repo.git" "$commit"
    fi
}

fetch lvgl "$work/lvgl-src" "$lvgl_commit"
git -C "$work/lvgl-src" checkout -q --detach "$lvgl_commit"
fetch lv_port_linux "$work/lv_port_linux" "$port_commit"

if [ ! -f "$work/stock/__init__.py" ]; then
    mkdir -p "$work/stock"
    ssh "${PRINTER_SSH:-kobra}" 'cat /useremain/rinkhals/.current/opt/rinkhals/ui/lvgl/__init__.py' > "$work/stock/__init__.py.tmp"
    mv "$work/stock/__init__.py.tmp" "$work/stock/__init__.py"
fi
printf '%s  %s\n' "$stock_binding_digest" "$work/stock/__init__.py" | sha256sum -c -

# The printer provides the exact installed uClibc and libstdc++ headers and libraries.
# The SSH command only reads these files. Compilation and linking run in WSL.
if [ ! -f "$work/sysroot/.complete" ]; then
    mkdir -p "$work/sysroot"
    ssh "${PRINTER_SSH:-kobra}" 'cd /useremain/rinkhals/.current &&
        tar -cf - usr/include lib/ld-uClibc.so.1 lib/ld-uClibc-1.0.44.so
    ' | tar -xf - -C "$work/sysroot"
    ssh "${PRINTER_SSH:-kobra}" 'cd /useremain/rinkhals/.current &&
        tar -cf - lib/libc.so.0 lib/libuClibc-1.0.44.so lib/libgcc_s.so.1 usr/lib/libstdc++.so.6 usr/lib/libstdc++.so.6.0.29
    ' | tar -xf - -C "$work/sysroot"
    touch "$work/sysroot/.complete"
fi

git -C "$work/lv_port_linux" show "$port_commit:lv_conf.h" > "$work/$mode-stock-conf.h"
if [ "$mode" = tuned ]; then
    png_fix="$PWD/PATCH-LVGL-PNG.diff"
    git -C "$work/lvgl-src" apply "$png_fix"
    trap 'git -C "$work/lvgl-src" apply -R "$png_fix"' EXIT
fi
python3 compile_lvgl.py "$mode" "${JOBS:-$(nproc)}"
