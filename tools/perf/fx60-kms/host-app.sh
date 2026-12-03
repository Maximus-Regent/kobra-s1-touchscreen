#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/perf/fx60-kms
mkdir -p build/headless evidence/headless
[[ -f build/kms_pixels-host.so ]] || bash build.sh
ln -sfn /home/z/kobra/scratch/design/assets/src-fonts build/headless/fonts
sed "s|/tmp/kobra-ui.log|$PWD/evidence/headless/app.log|g" main.py > build/headless/main.py
for mode in pan fade; do
    /home/z/venv-design/bin/python host_app.py "$mode" > "evidence/headless/$mode.log"
    tail -1 "evidence/headless/$mode.log"
done
