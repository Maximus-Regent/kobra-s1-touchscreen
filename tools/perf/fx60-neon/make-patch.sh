#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
files=(fbdev_180.py kms_display.py fx60.py fx_event_loop.py fx60.c fx60.h build.sh)
make_patch() {
    local base=$1 app=$2 patch_name=$3 check=build/patch-check-$1 file
    {
        diff -u --label a/main.py "../$base/main.py" --label b/main.py "$app" || [[ $? == 1 ]]
        for file in "${files[@]}"; do
            diff -u --label /dev/null /dev/null --label "b/$file" "$file" || [[ $? == 1 ]]
        done
    } > "$patch_name"
    mkdir -p "$check"
    cp "../$base/main.py" "$check/main.py"
    for file in "${files[@]}"; do
        rm -f -- "$check/$file"
    done
    patch --batch -p1 -d "$check" < "$patch_name"
    cmp "$app" "$check/main.py"
    for file in "${files[@]}"; do
        cmp "$file" "$check/$file"
    done
}
make_patch baseline main.py PATCH.diff
make_patch render render_main.py RENDER-ADDON.diff
