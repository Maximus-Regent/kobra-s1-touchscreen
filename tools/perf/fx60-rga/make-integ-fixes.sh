#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
work=$(mktemp -d .build/integ-fixes.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
bash copy-l8-kms.sh "$work/app"
patch -s --fuzz=0 -p1 -d "$work/app" <PATCH-INTEG.diff
patch -s --fuzz=0 -p1 -d "$work/app" <PATCH-INTEG-DELTA.diff
for path in fbdev_180.py kms_display.py instant_nav.py queued_pointer.py main.py ui_transition.py ui_transition_rows.c; do
    diff -u --label "a/$path" --label "b/$path" "$work/app/$path" "integ-fixes/$path" ||
        [[ $? == 1 ]]
done >PATCH-INTEG-FIXES-DELTA.diff
patch --dry-run --fuzz=0 -p1 -d "$work/app" <PATCH-INTEG-FIXES-DELTA.diff
