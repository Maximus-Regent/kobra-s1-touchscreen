#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
rm -f printer-sample/verification.ok
python3 prepare-printer-sample.py
export KOBRA_HOST_ASSETS="$PWD/printer-sample/packed"
export KOBRA_HOST_EXPECTED="$PWD/../look/printer_sample/expected"
for color in FFFFFF 9EA6B4 212721 E53935; do
    export KOBRA_HOST_FILAMENT=$color KOBRA_HOST_OUT="$PWD/printer-sample/$color"
    /home/z/venv-design/bin/python check-tint-host.py
done
python3 -c 'import json; print(json.load(open("printer-sample/packed/manifest.json"))["pack_id"])' > printer-sample/verification.ok
