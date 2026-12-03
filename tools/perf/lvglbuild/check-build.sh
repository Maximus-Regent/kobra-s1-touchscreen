#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work=${LVGL_WORK:-$HOME/lvglbuild-work}
export LVGL_WORK="$(realpath "$work")"
lib=lvgl-arm-linux-uclibc.so
mode=${1:-tuned}
case "$mode" in tuned|scalar) ;; *) exit 2 ;; esac
candidate=artifacts/$mode/$lib
mkdir -p results
readelf -W -h -A -d -V "$candidate" > "results/$mode-elf.txt"
sha256sum "$candidate" > "results/$mode-sha256.txt"
python3 verify_abi.py "$work/stock/$lib" "$candidate" results/cffi-layout.json --mode "$mode" | tee "results/$mode-abi.txt"
if [ "$mode" = tuned ]; then
    digest=$(sed -n "s/^_TUNED_SHA256 = '\([0-9a-f]*\)'$/\1/p" integ-candidate/lvgl_loader.py)
    printf '%s  %s\n' "$digest" "$candidate" | sha256sum -c -
fi

abi_dir=$PWD/abi
abi_results="$PWD/results/$mode-signatures"
mkdir -p "$abi_results"
cd "$abi_results"
python3 "$abi_dir/cffi_dump.py" --snapshot "$work/stock/__init__.py" > cffi_dump.json
python3 "$abi_dir/sigcheck.py" "$mode" | tee constants.txt
python3 "$abi_dir/abiclass.py" "$mode" > "abiclass-$mode.txt"
head -3 "abiclass-$mode.txt"
python3 "$abi_dir/resolve.py" "$mode" | tee classes.txt
