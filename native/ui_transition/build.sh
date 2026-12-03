#!/usr/bin/env bash
# Build app/artifacts/ui_transition.so: the NEON row compositor used for slide/fade transitions.
# Needs clang + lld and a uClibc ARM sysroot matching the printer (Rinkhals). Point LVGL_WORK at
# the directory holding that sysroot, or set SYSROOT directly.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=${OUT:-$here/../../app/artifacts}
sysroot=${SYSROOT:-${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot}
compiler=${LVGL_CC:-clang-18}
linker=${LVGL_LD:-ld.lld-18}
mkdir -p "$out"
obj=$(mktemp "$out/.ui-transition.XXXXXX")
trap 'rm -f -- "$obj"' EXIT
"$compiler" --target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" \
    -mcpu=cortex-a7 -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 \
    -Wall -Wextra -Werror -fPIC -c "$here/ui_transition_rows.c" -o "$obj"
"$linker" -shared -z defs -z noexecstack --hash-style=both \
    -o "$out/ui_transition.so" "$obj" -L "$sysroot/lib" -l:libc.so.0
file "$out/ui_transition.so" 2>/dev/null || true
