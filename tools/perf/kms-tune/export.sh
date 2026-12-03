#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
flavor=${1:-l8}
if [[ $flavor == l8 ]]; then
    base=l8-base candidate=l8-app output=PATCH-INTEG.diff
else
    [[ $flavor == ready ]]
    base=base candidate=app output=PATCH-READY.diff
fi
files=(kms_display.py fbdev_180.py main.py kobra-ui.sh app.sh kms-tunables.sh)
(
    for file in "${files[@]}"; do
        original=$base/$file label=a/$file
        context=3
        if [[ $flavor == ready && $file == main.py ]]; then
            # Keep the exact four-line event dispatch contiguous across Idle,
            # which inserts a wake event immediately after this block.
            python3 - <<'PY'
from pathlib import Path

base, app = (Path(tree, 'main.py').read_text().splitlines() for tree in ('base', 'app'))
target = '                if self.pointer.fd in ready:'
base_at, app_at = base.index(target), app.index(target) - 2
print('--- a/main.py\n+++ b/main.py')
print(f'@@ -{base_at + 1},4 +{app_at + 1},4 @@')
print('\n'.join('-' + line for line in base[base_at:base_at + 4]))
print('\n'.join('+' + line for line in app[app_at:app_at + 4]))
PY
            continue
        elif [[ $flavor == ready && $file == fbdev_180.py ]]; then
            context=2
        fi
        if [[ ! -f $original ]]; then
            original=/dev/null
            label=/dev/null
        fi
        rc=0
        diff -U"$context" --label "$label" --label "b/$file" "$original" "$candidate/$file" || rc=$?
        ((rc < 2)) || exit "$rc"
    done
) >"$output.tmp"
mv "$output.tmp" "$output"
patch --dry-run --fuzz=0 -d "$base" -p1 <"$output"
if [[ $flavor == l8 ]]; then
    exit 0
fi
for layer in L1-touchfeel L3-idle L4-files L4b-files; do
    tree=../../integ/stack/$layer/app
    [[ -d $tree ]] || continue
    echo "$layer"
    patch --dry-run --fuzz=0 -d "$tree" -p1 <"$output"
done
