#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
probe=$PWD/panel-l8-symbols.py
cd evidence/arm-scaler
vendor=$PWD
runtime=$vendor/rinkhals-python
sysroot=/home/z/memory-busybox-sysroot

if [[ ${1:-} == --fetch ]]; then
    mkdir -p "$runtime"
    # Read back only the deployed interpreter and standard-library pieces used by ctypes.
    ssh -o BatchMode=yes -o ConnectTimeout=5 kobra 'cd /useremain/rinkhals/.current &&
        tar -czf - usr/bin/python3.11 usr/lib/libpython3.11.so.1.0 \
            usr/lib/libffi.so.8 usr/lib/libffi.so.8.1.2 usr/lib/libpng16.so.16 \
            usr/lib/libpng16.so.16.39.0 usr/lib/libz.so.1 usr/lib/libz.so.1.* \
            usr/lib/python3.11/ctypes usr/lib/python3.11/encodings usr/lib/python3.11/*.py \
            usr/lib/python3.11/lib-dynload/_ctypes*.so usr/lib/python3.11/lib-dynload/_struct*.so' \
        > python-runtime.tar.gz
    tar -xzf python-runtime.tar.gz -C "$runtime"
fi

if [[ ${1:-} == --fetch-native ]]; then
    ssh -o BatchMode=yes -o ConnectTimeout=5 kobra cat /usr/lib/libdrm.so.2 > "$runtime/usr/lib/libdrm.so.2"
fi

build=/home/z/lvglbuild-work
perf=$vendor/../../../perf
arm=(qemu-arm -L "$sysroot" -E "LD_LIBRARY_PATH=$runtime/usr/lib:$vendor:$sysroot/lib:$build/sysroot/lib:$build/sysroot/usr/lib"
     "$runtime/usr/bin/python3.11")
"${arm[@]}" -I -B "$probe" --vendor "$vendor" | tee qemu-python.log
if [[ -f $runtime/usr/lib/libdrm.so.2 ]]; then
    "${arm[@]}" -B "$probe" --vendor "$vendor" --app-env "$build/stock/lvgl-arm-linux-uclibc.so" \
        libdrm.so.2 "$perf/instant-nav/build/fx_snapshot.so" "$perf/instant-nav/build/libinstant_fx.so" \
        "$perf/fx60-rga/integ/artifacts/ui_transition.so" | tee qemu-python-app.log
fi
