#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
patched=$(mktemp -d "$PWD/perf/patch-check.XXXXXX")
trap 'rm -f "$patched/main.py" "$patched/moon.py"; rmdir "$patched"' EXIT
verify() {
    local input=$1 expected=$2
    cp rebase-base/main.py rebase-base/moon.py "$patched/"
    patch -sd "$patched" --batch --forward --fuzz=0 --no-backup-if-mismatch -p1 < "$input"
    cmp "$patched/main.py" "$expected/main.py"
    cmp "$patched/moon.py" "$expected/moon.py"
    printf '%s applies byte for byte with zero fuzz\n' "$input"
}
cmp rebase-base/main.py ../design/app/main.py
cmp rebase-base/moon.py ../design/app/moon.py
verify PATCH.diff .
patch -sd "$patched" --batch --forward --fuzz=0 --no-backup-if-mismatch -p1 < filament_mock/PATCH.diff
cmp "$patched/main.py" integrated/main.py
cmp "$patched/moon.py" integrated/moon.py
verify INTEGRATE.diff integrated
python3 -m py_compile main.py moon.py integrated/main.py integrated/moon.py hero3d.py hero_tint.py \
    tools/pack_frames.py perf/exercise_widget.py perf/widget_app.py
for script in perf/*.sh; do bash -n "$script"; done
