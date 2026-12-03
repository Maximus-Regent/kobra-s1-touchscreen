#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
name=${1:?Provide the exact queued archive name}
[[ $name =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]
start=$PWD
out=$start/results/$name
sha256sum --check --status "$out/staged.sha256"
tmp=$(mktemp -d /tmp/fx60-joint-isolate.XXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/extracted"
tar -xf "$start/.build/joint-$name.tar" -C "$tmp/extracted"
host_python=${FX_HOST_PYTHON:-$HOME/venv-design/bin/python3}
for entry in session proxy base candidate; do
    (cd "$tmp/extracted" && "$host_python" -I "$start/check-joint-entry.py" \
        "$tmp/extracted" "$start/../motion/desktop" "$entry")
done
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
flags=(--target=arm-linux-uclibcgnueabihf --sysroot="$sysroot" -mcpu=cortex-a7
    -mfpu=neon-vfpv4 -mfloat-abi=hard -marm -O3 -Wall -Wextra -Werror)
"${LVGL_CC:-clang-18}" "${flags[@]}" -c neon-loader-start.S -o "$tmp/start.o"
emulator=$(command -v qemu-arm-static || command -v qemu-arm)
for arm in base candidate; do
    library="$tmp/extracted/$arm/artifacts/ui_transition.so"
    [[ -f $library ]] || continue
    check_flags=()
    if [[ $arm == candidate && -f $tmp/extracted/compare-pipelines ]]; then check_flags=(-DCHECK_PRIME=1); fi
    "${LVGL_CC:-clang-18}" "${flags[@]}" "${check_flags[@]}" -c check-integ-transition.c -o "$tmp/smoke.o"
    "${LVGL_LD:-ld.lld-18}" -z defs -z noexecstack --dynamic-linker /lib/ld-uClibc.so.1 \
        -o "$tmp/smoke" "$tmp/start.o" "$tmp/smoke.o" -L "$sysroot/lib" -l:libc.so.0 -l:ld-uClibc.so.1
    readelf -d "$library" | grep NEEDED
    "$emulator" -cpu cortex-a7 -L "$sysroot" "$tmp/smoke" "$library"
done
if [[ -f $tmp/extracted/fade-only ]]; then
    app=$tmp/extracted/candidate
    mkdir -p "$tmp/native/artifacts"
    cp "$app"/{ui_transition,ui_motion,kms_display,kms_restore,instant_nav,fbdev_180}.py "$tmp/native/"
    "${CC:-cc}" -O3 -shared -fPIC -Wall -Wextra -Werror "$app/ui_transition_rows.c" \
        -o "$tmp/native/artifacts/ui_transition.so"
    variant=fixes
    if grep -q first_submit_timeout "$app/ui_transition.py"; then variant=shipping; fi
    "$host_python" -I check-integ-transition.py "$tmp/native" .build/retest-latency-profile ../kms-tune "$variant"
    "$host_python" -I ../kms-tune/test_ownership.py "$tmp/native" -v
fi
sha256sum "$start/.build/joint-$name.tar"
