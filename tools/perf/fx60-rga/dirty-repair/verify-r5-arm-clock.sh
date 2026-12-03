#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
app=${1:-}
if [[ -z $app ]]; then
    root=${FX_REPAIR_TEST_SCRATCH:-$HOME/scratch/fx60-dirty-repair}
    mkdir -p "$root"
    app=$(mktemp -d "$root/r5-clock.XXXXXX")
    trap 'rm -rf -- "$app"' EXIT
    for file in main.py instant_nav.py kms_display.py rail_cadence.py; do
        cp "../../../integ/stack/L17.10-REL/app/$file" "$app/"
    done
    sha256sum -c PATCH-TAB-LATENCY-r5.sha256
    patch --batch --silent --fuzz=0 -p1 -d "$app" <PATCH-TAB-LATENCY-r5.diff
fi
vendor=$(realpath ../../../integ/evidence/arm-scaler/rinkhals-python/usr)
sysroot=${LVGL_WORK:-$HOME/lvglbuild-work}/sysroot
qemu-arm -cpu cortex-a7 -L "${FX_ARM_RUNTIME_SYSROOT:-$HOME/memory-busybox-sysroot}" \
    -E "LD_LIBRARY_PATH=$vendor/lib:$sysroot/lib:$sysroot/usr/lib" \
    "$vendor/bin/python3.11" -I -B - "$app" <<'PY'
import sys
import time
import ctypes as ct

# The archived runtime contains ctypes and time, sufficient to check the ABI.
with open(sys.argv[1] + '/rail_cadence.py') as source:
    binding = 'class ThreadUsage' + source.read().split('class ThreadUsage', 1)[1].split('def thread_cpu', 1)[0]
exec(binding)
before, after = ThreadUsage(), ThreadUsage()
assert getrusage(1, ct.byref(before)) == 0
cpu = time.thread_time_ns()
time.sleep(.005)
assert getrusage(1, ct.byref(after)) == 0
assert after.voluntary > before.voluntary and after.involuntary >= before.involuntary
assert time.thread_time_ns() >= cpu
print('PASS Cortex-A7 uClibc getrusage and UI CPU clock')
PY
