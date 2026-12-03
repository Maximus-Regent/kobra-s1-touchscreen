#!/usr/bin/env bash
set -euo pipefail
cd /home/z/kobra/scratch/ux-fix1
base=../integ/stack/L17.1-touch-grab/app
app=work/app
delta() { diff -u --label "$3" --label "$4" "$1" "$2" || [[ $? == 1 ]]; }
{
    for name in main.py moon.py; do delta "$base/$name" "$app/$name" "a/$name" "b/$name"; done
    delta /dev/null "$app/filament_color.py" /dev/null b/filament_color.py
} > PATCH-UX1.diff
sha256sum PATCH-UX1.diff > PATCH-UX1.diff.sha256
fresh=$(mktemp -d /tmp/kobra-ux-patch.XXXXXX)
trap 'rm -rf -- "$fresh"' EXIT
cp -a "$base/." "$fresh/"
patch --fuzz=0 --batch -p1 -d "$fresh" < PATCH-UX1.diff
diff -qr "$fresh" "$app"
python3 - "$base/main.py" "$fresh/main.py" <<'PY'
import ast
from pathlib import Path
import sys


def methods(path):
    source = Path(path).read_text()
    app = next(node for node in ast.parse(source).body if isinstance(node, ast.ClassDef) and node.name == 'App')
    return {method.name: ast.get_source_segment(source, method) for method in app.body if isinstance(method, ast.FunctionDef)}


base, patched = map(methods, sys.argv[1:])
for name in ('offline_actions', 'to_stock', 'reboot', 'move_command', 'start_print', 'dry', 'service_printmode'):
    assert base[name] == patched[name], name
print('Existing offline action handlers and printer command helpers match the frozen base.')
PY
sha256sum "$base/main.py" "$base/../SHA256SUMS"
cat PATCH-UX1.diff.sha256
