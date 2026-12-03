#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=../../integ/stack/L4-files/app
files=(app.sh kobra-ui.sh main.py moon.py kms_display.py)
mkdir -p l4-base l4-candidate
cp -p "$base"/*.py "$base"/*.sh l4-base/
cp -p l4-base/*.{py,sh} l4-candidate/
for file in "${files[@]}"; do
    diff3 -m -L L4-files -L L1-base -L L1-startup -- \
        "l4-base/$file" "l1-base/$file" "l1-candidate/$file" > "l4-candidate/$file" || code=$?
done
cp -p l1-candidate/startup.raw l4-candidate/
exit "${code:-0}"
