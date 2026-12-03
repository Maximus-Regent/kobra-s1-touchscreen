#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p .build
work=$(mktemp -d .build/integ-export.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
base=$work/app
bash copy-l8-kms.sh "$base"
files=(main.py instant_nav.py ui_transition.py ui_transition_rows.c build-transition.sh)
for file in "${files[@]}"; do
    original=$base/$file
    if [[ -f $original ]]; then
        original_label=a/$file
    else
        original=/dev/null
        original_label=/dev/null
    fi
    diff -u --label "$original_label" --label "b/$file" "$original" "integ/$file" || [[ $? == 1 ]]
done > PATCH-INTEG.diff
patch --dry-run --fuzz=0 -p1 -d "$base" < PATCH-INTEG.diff
