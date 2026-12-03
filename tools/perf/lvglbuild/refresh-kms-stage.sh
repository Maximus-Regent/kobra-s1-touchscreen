#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=$PWD/results/integ-panel
stage=$out/stage
cp integ-candidate/*.py "$stage/"
sed -i -e 's|/tmp/kobra-ui-app.pid|/tmp/lvglbuild/app.pid|g' \
    -e 's|/tmp/kobra-ui.log|/tmp/lvglbuild/app.log|g' "$stage/main.py"
cp panel-{probe,walk,fixture}.py panel-hold.sh "$stage/tools/"
sh -n "$stage/tools/panel-hold.sh"
python3 -m compileall -q "$stage"
tar --exclude='__pycache__' -cf "$out/payload.next.tar" -C "$stage" .
mv -f "$out/payload.next.tar" "$out/payload.tar"
