#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
out=$(mktemp -d .build/integ-verify.XXXXXX)
trap 'rm -rf -- "$out"' EXIT
host_python=${1:-python3}
variant=${2:-legacy}
[[ $variant == legacy || $variant == prime || $variant == fixes ]]
bash make-integ-patch.sh
bash copy-l8-kms.sh "$out/app"
patch -s --fuzz=0 -p1 -d "$out/app" < PATCH-INTEG.diff
if [[ $variant != legacy ]]; then
    bash make-integ-delta.sh
    patch -s --fuzz=0 -p1 -d "$out/app" <PATCH-INTEG-DELTA.diff
fi
if [[ $variant == fixes ]]; then
    bash make-integ-fixes.sh
    patch -s --fuzz=0 -p1 -d "$out/app" <PATCH-INTEG-FIXES-DELTA.diff
fi
python3 -m py_compile "$out/app/main.py" "$out/app/instant_nav.py" "$out/app/ui_transition.py"
bash "$out/app/build-transition.sh"
arm_lib="$out/app/artifacts/ui_transition.so"
needed=$(readelf -d "$arm_lib" | sed -n 's/.*Shared library: \[\(.*\)\].*/\1/p')
[[ $needed == libc.so.0 ]]

sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
flags=(--target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" -mcpu=cortex-a7
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -Wall -Wextra -Werror)
if [[ $variant != legacy ]]; then flags+=(-DCHECK_PRIME=1); fi
"${LVGL_CC:-clang-18}" "${flags[@]}" -c check-integ-transition.c -o "$out/smoke.o"
"${LVGL_CC:-clang-18}" "${flags[@]}" -c neon-loader-start.S -o "$out/start.o"
"${LVGL_LD:-ld.lld-18}" -z defs -z noexecstack --dynamic-linker /lib/ld-uClibc.so.1 \
    -o "$out/smoke" "$out/start.o" "$out/smoke.o" -L "$sysroot/lib" -l:libc.so.0 -l:ld-uClibc.so.1
emulator=$(command -v qemu-arm-static || command -v qemu-arm)
"$emulator" -cpu cortex-a7 -L "$sysroot" "$out/smoke" "$(realpath "$arm_lib")"

mkdir -p "$out/native/artifacts"
cp "$out/app"/{ui_transition,ui_motion,kms_display,kms_restore,instant_nav,fbdev_180}.py "$out/native/"
"${CC:-cc}" -O3 -shared -fPIC -Wall -Wextra -Werror "$out/app/ui_transition_rows.c" \
    -o "$out/native/artifacts/ui_transition.so"
"$host_python" check-integ-transition.py "$out/native" .build/retest-latency-profile ../kms-tune "$variant"
"$host_python" ../kms-tune/test_ownership.py "$out/native" -v
