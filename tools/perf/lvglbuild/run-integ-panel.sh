#!/bin/bash
# Prepare on WSL, take the FIFO reservation once, then run one paired panel hold.
set -euo pipefail
cd "$(dirname "$0")"
out=$PWD/results/integ-panel
if [[ ${1:-} == --prepare ]]; then out=$PWD/results/integ-panel-preflight; fi
[[ ! -e $out ]]
mkdir -p "$out/stage/tools" "$out/stage/artifacts/tuned"
stage=$out/stage
remote=/useremain/tmp/lvglbuild
runtime=/tmp/lvglbuild
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=5 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 kobra)
cp integ-candidate/*.py "$stage/"
sed -i -e 's|/tmp/kobra-ui-app.pid|/tmp/lvglbuild/app.pid|g' \
    -e 's|/tmp/kobra-ui.log|/tmp/lvglbuild/app.log|g' "$stage/main.py"
cp artifacts/tuned/lvgl-arm-linux-uclibc.so "$stage/artifacts/tuned/"
cp panel-{probe,walk,fixture}.py panel-hold.sh ../perf-lab/fixture.py \
    ../render/fixture-harness/fbprobe.py "$stage/tools/"
cp results/png-arm/check-png "$stage/tools/"
mkdir "$stage/fixtures"
PYTHONPATH=../perf-lab python3 -c 'import fixture,sys; fixture.prepare(sys.argv[1])' "$stage/fixtures"
python3 -m compileall -q "$stage"
tar --exclude='__pycache__' -cf "$out/payload.tar" -C "$stage" .
if [[ ${1:-} == --prepare ]]; then exit; fi

exec bash "$PWD/panel-dispatch.sh" "$out"
