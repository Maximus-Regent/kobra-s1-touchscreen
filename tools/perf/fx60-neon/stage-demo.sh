#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
bash build.sh
python3 fixtures.py
remote=/useremain/tmp/fx60-neon
ssh -T kobra "mkdir -p $remote/demo /tmp/fx60-neon"
scp -q fx60.py kms_display.py demo.py check-rows.py build/libfx60.so build/home.raw build/filament.raw "kobra:$remote/demo/"
ssh -T kobra "cd $remote/demo && python -B demo.py --probe && python -B check-rows.py libfx60.so"
