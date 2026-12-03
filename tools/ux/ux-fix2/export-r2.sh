#!/bin/bash
set -euo pipefail
cd /home/z/kobra
root=$PWD/scratch/ux-fix2
base=$PWD/scratch/integ/stack/L17.9-REL
candidate=/tmp/kobra-ux2-r2-app
files=(filament_color.py hero3d.py main.py moon.py rich_tints.py)
patch=$root/PATCH-UX2-r2.diff
: > "$patch"
for f in "${files[@]}"; do
    diff -u --label "a/$f" --label "b/$f" "$base/app/$f" "$candidate/$f" >> "$patch" || [[ $? == 1 ]]
done
stage=$(mktemp -d /tmp/kobra-ux2-r2-verify.XXXXXX)
for f in "${files[@]}"; do cp "$base/app/$f" "$stage/$f"; done
patch --batch --fuzz=0 -p1 -d "$stage" < "$patch"
for f in "${files[@]}"; do cmp "$stage/$f" "$candidate/$f"; done
python3 - "$stage" <<'PY'
from pathlib import Path
import sys
for path in sorted(Path(sys.argv[1]).glob('*.py')):
    compile(path.read_bytes(), path.name, 'exec')
    print('Syntax OK', path.name)
PY
(cd "$root" && sha256sum PATCH-UX2-r2.diff > PATCH-UX2-r2.diff.sha256 && sha256sum -c PATCH-UX2-r2.diff.sha256)
(cd "$base/app" && sha256sum -c ../SHA256SUMS > "$root/logs/base-manifest-r2.log")
printf 'Frozen app files matching manifest: '
wc -l < "$root/logs/base-manifest-r2.log"
echo "Fresh copies verified in $stage"
