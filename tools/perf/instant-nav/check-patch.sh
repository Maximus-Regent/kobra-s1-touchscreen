#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 export_patch.py
mkdir -p build
staged=$(mktemp -d "$PWD/build/check-patch.XXXXXX")
trap 'rm -r -- "$staged"' EXIT
base=build/ordered-base
cp "$base"/*.py "$base"/*.sh "$staged"
patch --fuzz=0 --batch -p1 -d "$staged" <PATCH-INTEG.diff
for file in app.sh fbdev_180.py instant_fx.c instant_nav.py kobra-ui.sh kms_display.py kms_restore.py main.py queued_pointer.py; do
    cmp "app/$file" "$staged/$file"
done
python3 - "$staged" <<'PY'
import sys
from pathlib import Path
for file in Path(sys.argv[1]).glob('*.py'):
    compile(file.read_bytes(), str(file), 'exec')
PY
sh -n panel-session.sh
sh -n app/app.sh
sh -n app/kobra-ui.sh
