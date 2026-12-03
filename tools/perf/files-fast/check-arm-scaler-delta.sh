#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
vendor=$(cd ../../integ/evidence/arm-scaler && pwd)
runtime=$vendor/rinkhals-python
sysroot=$HOME/memory-busybox-sysroot
stdlib=$HOME/files-fast-arm-stdlib
if [[ ${1:-} == --fetch ]]; then
    mkdir -p "$stdlib"
    scp -O -q -r -o BatchMode=yes -o ConnectTimeout=5 kobra:/usr/lib/python3.11/{logging,re,collections} "$stdlib/"
    shift
fi
app=${1:-$track/scalerfix}
qemu-arm -L "$sysroot" -E "LD_LIBRARY_PATH=$runtime/usr/lib:$vendor:$sysroot/lib:$HOME/lvglbuild-work/sysroot/lib" -E "KOBRA_SCALER_STDLIB=$stdlib" "$runtime/usr/bin/python3.11" -I -B "$track/check-scaler-delta.py" "$app" "$vendor"
