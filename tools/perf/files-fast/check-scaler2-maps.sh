#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
app=${1:-$PWD/scaler2}
vendor=$(cd ../../integ/evidence/arm-scaler && pwd)
runtime=$vendor/rinkhals-python
sysroot=$HOME/memory-busybox-sysroot
build=$HOME/lvglbuild-work
original=$runtime/usr/lib:$sysroot/lib:$build/sysroot/lib:$build/sysroot/usr/lib
launcher=$(sed -n 's/^  \(LD_LIBRARY_PATH=".*"\) \\$/\1/p' "$app/kobra-ui.sh")
[[ $launcher == 'LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/ac_lib/lib/third_lib"' ]]
launcher=${launcher/\/ac_lib\/lib\/third_lib/$vendor}

work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
cat > "$work/probe.py" <<'PY'
import ctypes as ct
import os
import sys
import time

sys.path.append(os.environ['KOBRA_SCALER_STDLIB'])
sys.path.insert(0, sys.argv[1])
import files_thumb_pixels as pixels

ct.CDLL(sys.argv[3], mode=ct.RTLD_GLOBAL)
ct.CDLL('libpng16.so.16')
ct.CDLL('libdrm.so.2')
pixels.VENDOR_LIB = sys.argv[2]
scaler = pixels.native_scaler()
if sys.argv[4] == 'after':
    assert scaler.scale is not None
    output = scaler.downscale(bytearray(b'\x80\x40\x20\xff' * (256 * 256)), 256, 256, 68, 68)
    assert len(output) == 68 * 68 * 4
    assert output[4 * (34 * 68 + 34):][:4] == b'\x80\x40\x20\xff'
    print('Vendor Lanczos verified with the appended path', file=sys.stderr)
else:
    assert scaler.scale is None, 'Expected dependency resolution failure without the append'
    for size in (256, 512, 1024):
        source = bytearray(b'\x80\x40\x20\xff' * (size * size))
        started = time.thread_time_ns()
        output = scaler.downscale(source, size, size, 68, 68, visible=lambda: True)
        assert output == b'\x80\x40\x20\xff' * (68 * 68)
        elapsed = (time.thread_time_ns() - started) / 1_000_000
        print(f'ARM QEMU area fallback {size}x{size}: {elapsed:.1f} ms worker CPU', file=sys.stderr)
with open('/proc/self/maps') as maps:
    for name in sorted({line.split(maxsplit=5)[-1].strip() for line in maps
                        if '/lib' in line and line.rsplit('/', 1)[-1].startswith(
                            ('libc.so.0', 'libuClibc-', 'libpng', 'libdrm'))}):
        print(name)
PY

probe() {
    qemu-arm -L "$sysroot" -E "LD_LIBRARY_PATH=$1" -E "KOBRA_SCALER_STDLIB=$HOME/files-fast-arm-stdlib" \
        "$runtime/usr/bin/python3.11" -I -B "$work/probe.py" "$app" "$vendor" \
        "$build/stock/lvgl-arm-linux-uclibc.so" "$2"
}
LD_LIBRARY_PATH=$original
probe "$LD_LIBRARY_PATH" before > "$work/before"
eval "$launcher"
probe "$LD_LIBRARY_PATH" after > "$work/after"
for lib in 'libc.so.0|libuClibc-' libpng libdrm; do
    grep -E "$lib" "$work/after"
done
diff -u "$work/before" "$work/after"
printf 'Mapped ARM libc, libpng and libdrm matched before and after the launcher append.\n'
