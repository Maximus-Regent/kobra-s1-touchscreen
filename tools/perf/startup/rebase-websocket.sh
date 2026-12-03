#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
base=../../integ/stack/L4b-files/app
files=(app.sh kobra-ui.sh main.py kms_display.py)
mkdir -p websocket-base websocket-candidate
cp -p "$base"/*.py "$base"/*.sh websocket-base/
(cd websocket-base && git apply ../../moonclient/PATCH-INTEG.diff)
actual=$(sha256sum websocket-base/moon.py)
case "$actual" in b5cd237005faf047736b36963d4c903377ec5ceb5edad09abbd49ac339fc01a0\ *) ;; *) exit 1 ;; esac
cp -p websocket-base/*.{py,sh} websocket-candidate/
for file in "${files[@]}"; do
    diff3 -m -L L4b-moonclient -L L4 -L L4-startup -- \
        "websocket-base/$file" "l4-base/$file" "l4-candidate/$file" > "websocket-candidate/$file" || code=$?
done
cp -p l4-candidate/startup.raw websocket-candidate/
exit "${code:-0}"
