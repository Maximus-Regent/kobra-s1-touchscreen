#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
write_patch() {
    local base=$1 output=$2 name
    shift 2
    {
        for name in "$@"; do
            if [[ -f $base/$name ]]; then
                diff -u --label "a/$name" --label "b/$name" "$base/$name" "$name" || [[ $? == 1 ]]
            else
                diff -u --label /dev/null --label "b/$name" /dev/null "$name" || [[ $? == 1 ]]
            fi
        done
    } > "$output"
    local check_dir
    check_dir=$(mktemp -d .build/patch-check.XXXXXX)
    cp "$base/main.py" "$check_dir/"
    if [[ -f $base/kms_display.py ]]; then cp "$base/kms_display.py" "$check_dir/"; fi
    patch --dry-run -p1 -d "$check_dir" < "$output"
    rm -f "$check_dir/main.py" "$check_dir/kms_display.py"
    rmdir "$check_dir"
}

fx=(build.sh fx_rga.cpp fx_blend_probe.h fx_scanout.py fx_transition.py fx_worker.py)
write_patch ../baseline PATCH.diff main.py fbdev_180.py kms_display.py thumb_cache.py "${fx[@]}"
write_patch ../pipeline PIPELINE-ADDON.diff main.py kms_display.py "${fx[@]}"
