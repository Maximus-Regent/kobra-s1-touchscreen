#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${LVGL_WORK:-$HOME/lvglbuild-work}
sysroot=$work/sysroot
output=$PWD/results/png-arm
stock=$work/stock
tuned=$PWD/artifacts/tuned
lib=lvgl-arm-linux-uclibc.so
mkdir -p "$output"

flags=(-target armv7a-unknown-linux-gnueabihf --sysroot="$sysroot"
       -mcpu=cortex-a7 -mfloat-abi=hard -marm)
clang-18 "${flags[@]}" -c png-crt.S -o "$output/crt.o"
clang-18 "${flags[@]}" -O2 -nostdlibinc -isystem "$sysroot/usr/include" -DLV_CONF_INCLUDE_SIMPLE \
    -I "$work/tuned" -I "$work/lvgl-src" -c check-png-arm.c -o "$output/check.o"
ld.lld-18 -dynamic-linker /lib/ld-uClibc.so.1 -z noexecstack -o "$output/check-png" \
    "$output/crt.o" "$output/check.o" -L "$stock" -L "$sysroot/lib" -L "$sysroot/usr/lib" \
    -rpath-link "$sysroot/lib" -rpath-link "$sysroot/usr/lib" -l:"$lib" -l:libc.so.0
clang-18 "${flags[@]}" -O2 -nostdlibinc -isystem "$sysroot/usr/include" -DLV_CONF_INCLUDE_SIMPLE \
    -I "$work/tuned" -I "$work/lvgl-src" -c check-rotate-arm.c -o "$output/rotate.o"
ld.lld-18 -dynamic-linker /lib/ld-uClibc.so.1 -z noexecstack -o "$output/check-rotate" \
    "$output/crt.o" "$output/rotate.o" -L "$stock" -L "$sysroot/lib" -L "$sysroot/usr/lib" \
    -rpath-link "$sysroot/lib" -rpath-link "$sysroot/usr/lib" -l:"$lib" -l:libc.so.0
PYTHONPATH=../perf-lab python3 -c 'import fixture,sys; fixture.write_png(__import__("pathlib").Path(sys.argv[1]),512,1)' \
    "$output/oversize.png"

for mode in stock tuned; do
    dir=$stock
    [[ $mode != tuned ]] || dir=$tuned
    qemu-arm -cpu cortex-a7 -L "$sysroot" \
        -E "LD_LIBRARY_PATH=$dir:$sysroot/lib:$sysroot/usr/lib" \
        "$output/check-rotate" | tee "$output/$mode-kms-rotate.log"
    for cache in default 512 2048; do
        qemu-arm -cpu cortex-a7 -L "$sysroot" \
            -E "LD_LIBRARY_PATH=$dir:$sysroot/lib:$sysroot/usr/lib" \
            "$output/check-png" "$output/oversize.png" "$cache" 32 > "$output/$mode-$cache.log"
        grep '^{' "$output/$mode-$cache.log" | tee "$output/$mode-$cache.json"
    done
done
python3 - "$output" <<'PY'
import json
from pathlib import Path
import sys

directory = Path(sys.argv[1])
for mode in ('stock', 'tuned'):
    for cache in ('default', 512, 2048):
        result = json.loads((directory / f'{mode}-{cache}.json').read_text())
        expected = 0 if (mode, cache) == ('stock', 512) else 32
        assert result['opened'] == expected, result
        assert result['cached'] == (32 if cache == 2048 else 0), result
        assert result['uncached'] == (0 if cache == 2048 else expected), result
PY
