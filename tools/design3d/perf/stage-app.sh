#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p staged
if [[ ${1:-} != --frozen ]]; then
    python3 rebase-home.py
    bash check-patch.sh
fi
stage() {
    sed -e 's#/tmp/kobra-ui-app[.]pid#/tmp/design3d/app.pid#g' \
        -e 's#/tmp/kobra-ui[.]log#/tmp/design3d/app.log#g' \
        -e 's#/tmp/kobra-ui[.]pid#/tmp/design3d/supervisor.pid#g' \
        -e 's#/tmp/kobra-ui[.]out#/tmp/design3d/supervisor.out#g' \
        "$1" > "$2"
}
stage ../integrated/main.py staged/main.py
stage ../integrated/moon.py staged/moon.py
stage ../rebase-base/moon.py staged/baseline_moon.py
for name in app.sh kobra-ui.sh; do
    stage "../../design/app/$name" "staged/$name"
done
stage ../rebase-base/main.py staged/baseline_main.py
if [[ ${1:-} == --frozen ]]; then
    stack=../../integ/stack/L8-pre-kms/app
    cp "$stack/ui_motion.py" staged/ui_motion.py
    cp ../integ3d/home/hero3d.py staged/hero3d_integ.py
    cp ../integ3d/home/hero_layout.py staged/hero_layout.py
    python3 - "$stack/main.py" staged/widget_lifecycle.py <<'PY'
import ast
from pathlib import Path
import sys

source, output = map(Path, sys.argv[1:])
code = source.read_text()
names = {'widget_event', 'delete_widgets', 'release_widget_refs'}
parts = [ast.get_source_segment(code, node) for node in ast.parse(code).body
         if isinstance(node, ast.FunctionDef) and node.name in names]
assert len(parts) == len(names)
output.write_text('import lvgl as lv\n\n_retired_widgets = []\n\n' + '\n\n'.join(parts) + '\n')
PY
fi
if grep -nE 'kobra-ui-app[.]pid|kobra-ui[.]log' staged/*.py staged/*.sh; then exit 1; fi
