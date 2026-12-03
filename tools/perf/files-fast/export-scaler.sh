#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
track=$PWD
base=../../integ/sprint-stack/L8-kms-idle-noflash-memgate/app
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
(
    for file in files_thumb_pixels.py thumb_cache.py; do
        status=0
        diff -u --label "a/$file" --label "b/$file" "$base/$file" "scalerfix/$file" || status=$?
        [[ $status == 1 ]]
    done
) > "$work/delta"
mkdir "$work/source" "$work/unpacked"
cp -a "$base/." "$work/source/"
patch --batch --forward --fuzz=0 -d "$work/source" -p1 < "$work/delta"
for file in files_thumb_pixels.py thumb_cache.py; do cmp "scalerfix/$file" "$work/source/$file"; done
tar -cf "$work/app.tar" -C "$work/source" .
tar -xf "$work/app.tar" -C "$work/unpacked"
{
    python3 -I -B check-scaler-delta.py "$work/unpacked"
    "$HOME/venv-design/bin/python" -I -B check-memgate.py "$work/unpacked"
    bash check-arm-scaler-delta.sh "$work/unpacked"
} | tee results/scaler-delta-host.txt
mv "$work/delta" "$track/PATCH-SCALER-DELTA.diff"
