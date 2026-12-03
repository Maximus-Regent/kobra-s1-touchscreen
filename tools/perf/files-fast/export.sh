#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
test -e ../../integ/READY
source_tree=../../integ/stack/L3-idle/app
files=(main.py moon.py thumb_cache.py files_thumb_pixels.py)
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
(
    for f in "${files[@]}"; do
        if [[ -f $source_tree/$f ]]; then
            cmp "$source_tree/$f" "base/$f"
            before="base/$f"
            label="a/$f"
        else
            before=/dev/null
            label=/dev/null
        fi
        status=0
        diff -u --label "$label" --label "b/$f" "$before" "app/$f" || status=$?
        (( status <= 1 ))
    done
) > "$work/patch.diff"
cp -a "$source_tree/." "$work/"
(cd "$work" && patch --batch --fuzz=0 -p1 < patch.diff)
for f in "${files[@]}"; do cmp "app/$f" "$work/$f"; done
mv "$work/patch.diff" PATCH-INTEG.diff
