#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=../../integ/stack/L1-touchfeel/app
files=(app.sh kobra-ui.sh main.py moon.py)
mkdir -p l1-base l1-candidate
cp -p "$base"/*.py "$base"/*.sh l1-base/
cp -p l1-base/*.{py,sh} l1-candidate/
for file in "${files[@]}"; do
    diff3 -m -L L1-touchfeel -L kms-base -L KMS-startup -- \
        "l1-base/$file" "kms-base/$file" "kms-candidate/$file" > "l1-candidate/$file" || code=$?
done
cp -p kms-candidate/startup.raw l1-candidate/
exit "${code:-0}"
