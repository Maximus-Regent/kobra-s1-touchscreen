#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
work=$(mktemp -d .build/integ-delta.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
bash copy-l8-kms.sh "$work/app"
patch -s --fuzz=0 -p1 -d "$work/app" <PATCH-INTEG.diff
for path in instant_nav.py ui_transition.py ui_transition_rows.c kms_display.py main.py; do
    diff -u --label "a/$path" --label "b/$path" "$work/app/$path" "integ-delta/$path" ||
        [[ $? == 1 ]]
done >PATCH-INTEG-DELTA.diff
patch --dry-run --fuzz=0 -p1 -d "$work/app" <PATCH-INTEG-DELTA.diff
